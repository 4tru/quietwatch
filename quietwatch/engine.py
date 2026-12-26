"""Audio maths and warning logic, independent of Qt and recording devices."""
from dataclasses import dataclass
import math
import numpy as np

FLOOR = -90.0
SAMPLE_RATE = 48_000
# 50 ms analysis windows. A warning needs sustained sound, not one stray click.
WINDOW = 2400
COLORS = ("#55e6bd", "#e8d178", "#ffac69", "#ff647e")
LABELS = ("Quiet", "Getting louder", "Too loud", "Very loud")
GUIDANCE = (
    "You're keeping it down.",
    "Ease your voice a little.",
    "Lower your voice now.",
    "Take a breath and speak softly.",
)

def amplitude_db(amplitude: float) -> float:
    return max(FLOOR, 20 * math.log10(max(amplitude, 10 ** (FLOOR / 20))))

def pcm_levels(data: bytes) -> tuple[float, float]:
    samples = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768
    if not samples.size:
        return FLOOR, FLOOR
    return amplitude_db(float(np.sqrt(np.mean(samples ** 2)))), amplitude_db(float(np.max(np.abs(samples))))

def severity(db: float, limit: float) -> int:
    return sum(db >= limit + delta for delta in (0, 6, 12))

@dataclass
class Meter:
    limit: float = -32.0
    rms: float = FLOOR
    peak: float = FLOOR
    max_rms: float = FLOOR
    state: int = 0
    pending: int = 0
    pending_for: float = 0.0
    clipping: bool = False

    def reset(self):
        self.rms = self.peak = self.max_rms = FLOOR
        self.state = self.pending = 0
        self.pending_for = 0
        self.clipping = False

    def update(self, rms: float, peak: float, dt: float = .05) -> None:
        # Smooth in power domain with fast attack and slower release.
        tau = .10 if rms > self.rms else .40
        alpha = 1 - math.exp(-dt / tau)
        power = (1 - alpha) * 10 ** (self.rms / 10) + alpha * 10 ** (rms / 10)
        self.rms = max(FLOOR, 10 * math.log10(max(power, 1e-9)))
        self.peak = max(peak, self.peak - 22 * dt)
        self.max_rms = max(self.rms, self.max_rms)
        self.clipping = peak >= -.2
        next_state = severity(self.rms, self.limit)
        if next_state < self.state:
            next_state = severity(self.rms + 1.5, self.limit)
        if next_state != self.pending:
            self.pending = next_state
            self.pending_for = 0
        self.pending_for += dt
        if self.pending != self.state and self.pending_for >= (.25 if self.pending > self.state else .65):
            self.state = self.pending
