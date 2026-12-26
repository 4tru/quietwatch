"""Qt 6 UI and read-only PulseAudio/PipeWire audio input."""
from __future__ import annotations
import argparse
from collections import deque
import json
import math
import os
import shutil
import subprocess
import sys
import time

from PyQt6.QtCore import Qt, QProcess, QTimer, QRectF, QPointF, QSettings
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QLinearGradient, QPainterPath, QIcon
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QComboBox, QSlider,
    QHBoxLayout, QVBoxLayout, QFrame, QGridLayout, QSystemTrayIcon, QMenu, QSizePolicy,
)
from .engine import Meter, pcm_levels, FLOOR, WINDOW, COLORS, LABELS, GUIDANCE

BG="#0b0f17"
PANEL="#111925"
BORDER="#243143"
INK="#eef4fc"
MUTED="#96a7bc"
FONT="Inter"
PRESETS={"Night / cautious":-38,"Balanced":-32,"Relaxed":-24}
STYLE=f"""
QWidget {{background:{BG};color:{INK};font-family:Inter, sans-serif;font-size:13px;}}
QFrame[card="true"] {{background:{PANEL};border:1px solid {BORDER};border-radius:16px;}}
QFrame[card="true"] QLabel {{background:transparent;}}
QLabel[muted="true"] {{color:{MUTED}; font-size:12px;}}
QPushButton {{min-height:19px;background:#202d3c;color:{INK};border:1px solid #33445a;border-radius:9px;padding:10px 14px;font-weight:600;}}
QPushButton:hover {{background:#2b3b50;}}
QPushButton:pressed {{background:#182331;}}
QPushButton#primary {{background:#55e6bd;color:#09291f;border:none;font-weight:800;}}
QPushButton#primary:hover {{background:#85f2d3;}}
QPushButton:disabled {{color:#687788;background:#16202d;border-color:#253143;}}
QComboBox {{min-height:19px;background:#0e1621;border:1px solid #33445a;padding:9px;border-radius:8px;}}
QComboBox QAbstractItemView {{background:#192433;selection-background-color:#35455c;}}
QSlider::groove:horizontal {{height:7px;background:#2a3747;border-radius:3px;}}
QSlider::sub-page:horizontal {{background:#55e6bd;border-radius:3px;}}
QSlider::handle:horizontal {{background:#e8fff7;width:18px;margin:-6px 0;border-radius:9px;}}
QMenu {{background:#16202d;border:1px solid #33445a;padding:5px;}}
QMenu::item {{padding:7px 20px;}} QMenu::item:selected {{background:#2b3b50;}}
"""

def label(text, size=None, bold=False, muted=False):
    w=QLabel(text)
    if size or bold:
        f=w.font()
        if size:f.setPointSize(size)
        f.setBold(bold)
        w.setFont(f)
        w.setStyleSheet(f"font-size:{size or 10}pt;font-weight:{700 if bold else 400};")
    if muted: w.setProperty("muted",True)
    return w

def card():
    w=QFrame();w.setProperty("card",True)
    box=QVBoxLayout(w);box.setContentsMargins(20,18,20,18);box.setSpacing(11)
    return w,box

def source_list():
    """Return hardware source IDs, never loopback monitors."""
    try:
        proc=subprocess.run(["pactl","--format=json","list","sources"],capture_output=True,text=True,timeout=2,check=True)
        sources=json.loads(proc.stdout)
        return [(s["name"],s.get("description",s["name"])) for s in sources if not s["name"].endswith(".monitor")]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return []

class LevelBar(QWidget):
    def __init__(self,meter,compact=False):
        super().__init__();self.m=meter;self.compact=compact
        self.setMinimumHeight(56 if compact else 64)
        self.setAccessibleName("Microphone volume meter")
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w=self.width(); h=self.height()
        x=2;y=7;bw=w-4;bh=22 if self.compact else 29
        position=lambda db: x+max(0,min(1,(db+60)/60))*bw
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#243044"));p.drawRoundedRect(QRectF(x,y,bw,bh),6,6)
        level_end=position(self.m.rms)
        for i in range(40):
            xx=x+i*bw/40
            db=-60+60*(i+.5)/40
            zone=sum(db>=self.m.limit+d for d in (0,6,12))
            col=QColor(COLORS[zone]); col.setAlpha(255 if xx<level_end else 42)
            p.setBrush(col);p.drawRoundedRect(QRectF(xx+1,y+2,max(1,bw/40-2),bh-4),2,2)
        px=position(self.m.peak)
        p.setPen(QPen(QColor("#f4f7fa"),2));p.drawLine(QPointF(px,y-2),QPointF(px,y+bh+2))
        for i,value in enumerate((-60,-45,-30,-15,0)):
            pos=position(value);p.setPen(QColor(MUTED))
            p.setFont(QFont(FONT,9))
            p.drawText(QRectF(max(0,min(w-42,pos-21)),y+bh+8,42,18),Qt.AlignmentFlag.AlignHCenter,str(value))
        # Thresholds remain visible even when the meter is silent.
        for delta,c in zip((0,6,12),COLORS[1:]):
            xx=position(self.m.limit+delta);p.setPen(QPen(QColor(c),1))
            p.drawLine(QPointF(xx,y),QPointF(xx,y+bh))
        p.end()

class History(QWidget):
    def __init__(self,values,meter):
        super().__init__();self.values=values;self.m=meter
        self.setMinimumHeight(125);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Recent microphone loudness history")
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(38,8,self.width()-46,self.height()-30);v=list(self.values)
        def yy(db):return r.bottom()-max(0,min(1,(db+60)/60))*r.height()
        for db in (-60,-40,-20,0):
            y=yy(db);p.setPen(QPen(QColor(BORDER),1));p.drawLine(QPointF(r.left(),y),QPointF(r.right(),y))
            p.setPen(QColor(MUTED));p.setFont(QFont(FONT,9));p.drawText(QRectF(0,y-8,32,16),Qt.AlignmentFlag.AlignRight,str(db))
        p.setPen(QPen(QColor("#e8d178"),1,Qt.PenStyle.DashLine));p.drawLine(QPointF(r.left(),yy(self.m.limit)),QPointF(r.right(),yy(self.m.limit)))
        if len(v)>1:
            path=QPainterPath()
            for i,db in enumerate(v):
                x=r.right()-(len(v)-1-i)*r.width()/299
                if i==0:path.moveTo(x,yy(db))
                else:path.lineTo(x,yy(db))
            cover=QPainterPath(path);cover.lineTo(r.right(),r.bottom());cover.lineTo(r.right()-(len(v)-1)*r.width()/299,r.bottom());cover.closeSubpath()
            g=QLinearGradient(r.topLeft(),r.bottomLeft());g.setColorAt(0,QColor(85,230,189,75));g.setColorAt(1,QColor(85,230,189,3))
            p.fillPath(cover,QBrush(g));p.setPen(QPen(QColor("#55e6bd"),2));p.drawPath(path)
        p.setPen(QColor(MUTED));p.drawText(QRectF(r.left(),r.bottom()+6,r.width(),17),Qt.AlignmentFlag.AlignLeft,"15s ago");p.drawText(QRectF(r.left(),r.bottom()+6,r.width(),17),Qt.AlignmentFlag.AlignRight,"Now")
        p.end()

class Overlay(QWidget):
    def __init__(self,main):
        super().__init__(None,Qt.WindowType.Tool|Qt.WindowType.WindowStaysOnTopHint)
        self.main=main;self.setWindowTitle("QuietWatch · Compact monitor");self.setFixedWidth(340)
        self.setStyleSheet(STYLE); layout=QVBoxLayout(self);layout.setContentsMargins(15,13,15,12);layout.setSpacing(5)
        top=QHBoxLayout();top.addWidget(label("◉  QUIETWATCH",10,True));top.addStretch()
        close=QPushButton("Full view");close.clicked.connect(self.restore);top.addWidget(close);layout.addLayout(top)
        self.state=label("Paused",15,True);layout.addWidget(self.state)
        self.level=LevelBar(main.m,True);layout.addWidget(self.level)
        self.hint=label("Start monitoring in the main window",muted=True);layout.addWidget(self.hint)
    def restore(self):self.hide();self.main.showNormal();self.main.raise_()
    def refresh(self):
        self.state.setText(f"{LABELS[self.main.m.state]}   ·   {self.main.m.rms:.0f} dBFS" if self.main.running else "Paused")
        self.state.setStyleSheet("font-size:15pt;font-weight:700;color:"+ (COLORS[self.main.m.state] if self.main.running else MUTED))
        self.hint.setText(GUIDANCE[self.main.m.state] if self.main.running else "Microphone inactive")
        self.level.update()

class MainWindow(QMainWindow):
    def __init__(self,demo=False):
        super().__init__()
        self.demo=demo;self.setWindowTitle("QuietWatch | Nighttime voice monitor")
        self.setMinimumSize(900,820);self.resize(1040,850)
        self.settings=QSettings("QuietWatch","QuietWatch")
        self.m=Meter(limit=float(self.settings.value("limit",-32)))
        self.m.limit=max(-55,min(-12,self.m.limit))
        self.history=deque(maxlen=300);self.buffer=bytearray();self.running=False;self.last_audio=0
        self.session_started=0;self.warning_time=0.;self.samples=0
        self.proc=QProcess(self);self.proc.readyReadStandardOutput.connect(self.on_audio)
        self.proc.errorOccurred.connect(self.process_error);self.proc.finished.connect(self.process_end)
        self.error_text="";self.closing=False;self.overlay=Overlay(self)
        root=QWidget();self.setCentralWidget(root);layout=QVBoxLayout(root);layout.setContentsMargins(27,24,27,24);layout.setSpacing(17)
        header=QHBoxLayout();brand=QVBoxLayout();brand.setSpacing(2)
        brand.addWidget(label("◉   QUIETWATCH",12,True));brand.addWidget(label("Stay in the game. Keep the house quiet.",muted=True))
        header.addLayout(brand);header.addStretch()
        self.status=label("○  MIC OFF",10,True);self.status.setStyleSheet("color:#96a7bc");header.addWidget(self.status)
        self.primary=QPushButton("Start monitoring");self.primary.setObjectName("primary");self.primary.clicked.connect(self.toggle);header.addWidget(self.primary)
        layout.addLayout(header)
        body=QHBoxLayout();body.setSpacing(16);left=QVBoxLayout();left.setSpacing(16);right=QVBoxLayout();right.setSpacing(16)
        hero,hero_box=card();heading=QHBoxLayout();heading.addWidget(label("LIVE LOUDNESS",10,True,True));heading.addStretch()
        heading.addWidget(label("RELATIVE MIC LEVEL",9,False,True));hero_box.addLayout(heading)
        self.big=label("—",43,True);self.big.setStyleSheet("font-size:43pt;font-weight:700;color:#eef4fc");hero_box.addWidget(self.big)
        self.zone=label("Ready when you are",19,True);hero_box.addWidget(self.zone)
        self.guidance=label("Press Start monitoring. No audio is saved.",muted=True);self.guidance.setWordWrap(True);hero_box.addWidget(self.guidance)
        self.meter=LevelBar(self.m);hero_box.addWidget(self.meter)
        legend=QHBoxLayout()
        for c,l in zip(COLORS,LABELS):
            t=label("● "+l,9);t.setStyleSheet("color:"+c);legend.addWidget(t)
        hero_box.addLayout(legend);left.addWidget(hero)
        plot,plot_box=card();ph=QHBoxLayout();ph.addWidget(label("Voice history",14,True));ph.addStretch();ph.addWidget(label("LAST 15 SECONDS",9,False,True));plot_box.addLayout(ph)
        self.graph=History(self.history,self.m);plot_box.addWidget(self.graph,1);left.addWidget(plot,1)
        stats,stats_box=card();statrow=QHBoxLayout()
        self.peak=label("—",19,True);self.maximum=label("—",19,True);self.warning=label("0%",19,True)
        for name,value in (("Peak · dBFS",self.peak),("Session max · dBFS",self.maximum),("Above limit",self.warning)):
            col=QVBoxLayout();col.addWidget(label(name,10,False,True));col.addWidget(value);statrow.addLayout(col,1)
        stats_box.addLayout(statrow);left.addWidget(stats)
        controls,control_box=card();controls.setMaximumWidth(350)
        control_box.addWidget(label("Your quiet zone",16,True));text=label("Set a limit that suits your room and microphone.",muted=True);text.setWordWrap(True);control_box.addWidget(text)
        control_box.addWidget(label("Microphone",10,True,True))
        self.devices=QComboBox();self.devices.addItem("System default",None)
        for key,name in source_list():self.devices.addItem(name,key)
        chosen=self.settings.value("source","")
        for i in range(self.devices.count()):
            if self.devices.itemData(i)==chosen:self.devices.setCurrentIndex(i)
        self.devices.currentIndexChanged.connect(self.device_changed);control_box.addWidget(self.devices)
        control_box.addWidget(label("Sensitivity preset",10,True,True))
        self.preset=QComboBox();self.preset.addItems([*PRESETS,"Custom"])
        self.preset.setCurrentText(next((k for k,v in PRESETS.items() if v==self.m.limit),"Custom"))
        self.preset.currentTextChanged.connect(self.apply_preset);control_box.addWidget(self.preset)
        self.limit_text=label("",14,True);control_box.addWidget(self.limit_text)
        self.slider=QSlider(Qt.Orientation.Horizontal);self.slider.setRange(-55,-12);self.slider.setValue(round(self.m.limit));self.slider.valueChanged.connect(self.limit_changed);control_box.addWidget(self.slider)
        range_row=QHBoxLayout();range_row.addWidget(label("More sensitive",9,False,True));range_row.addStretch();range_row.addWidget(label("Less sensitive",9,False,True));control_box.addLayout(range_row)
        self.calibrate=QPushButton("Calibrate from a quiet voice");self.calibrate.setEnabled(False);self.calibrate.clicked.connect(self.calibration);control_box.addWidget(self.calibrate)
        self.cal_hint=label("Speak at a comfortable nighttime level, then press Calibrate. No recording is saved.",muted=True);self.cal_hint.setWordWrap(True);control_box.addWidget(self.cal_hint)
        control_box.addStretch();right.addWidget(controls,1)
        desk,desk_box=card();desk.setMaximumWidth(350);desk_box.addWidget(label("Gaming mode",14,True))
        b=QPushButton("Open compact monitor");b.clicked.connect(self.show_overlay);desk_box.addWidget(b)
        desc=label("Keep a smaller meter beside your game. Borderless games work best; Wayland and exclusive fullscreen may limit always-on-top.",muted=True);desc.setWordWrap(True);desk_box.addWidget(desc)
        reset=QPushButton("Reset session stats");reset.clicked.connect(self.reset);desk_box.addWidget(reset);right.addWidget(desk)
        body.addLayout(left,3);body.addLayout(right,2);layout.addLayout(body,1)
        footer=QHBoxLayout();footer.addWidget(label("LOCAL ONLY  ·  No recordings, uploads or account",9,False,True));footer.addStretch();footer.addWidget(label("v0.1.0   •   Linux preview",9,False,True));layout.addLayout(footer)
        self.setStyleSheet(STYLE);self.limit_changed(self.slider.value())
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(50)

    def apply_preset(self,name):
        if name in PRESETS:self.slider.setValue(PRESETS[name])
    def limit_changed(self,n):
        self.m.limit=float(n);self.settings.setValue("limit",n)
        self.limit_text.setText(f"Warning starts at {n} dBFS")
        self.preset.blockSignals(True);self.preset.setCurrentText(next((k for k,v in PRESETS.items() if v==n),"Custom"));self.preset.blockSignals(False)
        self.meter.update();self.graph.update()
    def device_changed(self,_):
        self.settings.setValue("source",self.devices.currentData() or "")
        if self.running:
            self.stop();self.start()
    def calibration(self):
        if not self.running or self.m.rms < -65:
            self.cal_hint.setText("Speak a little first; your current input is too quiet to calibrate.");return
        # Use the recent 0.7 seconds, ignoring near silence; reserve 3 dB headroom.
        recent=sorted(v for v in list(self.history)[-14:] if v>-65)
        if len(recent)<5:
            self.cal_hint.setText("Keep speaking softly for a moment, then try again.");return
        target=round(recent[int((len(recent)-1)*.8)]+3)
        self.slider.setValue(max(-55,min(-12,target)))
        self.cal_hint.setText(f"Calibrated at {self.slider.value()} dBFS. Adjust the slider if needed.")
    def show_overlay(self):
        self.overlay.refresh();self.overlay.show();self.overlay.raise_()
    def reset(self):
        self.m.reset();self.history.clear();self.warning_time=0;self.samples=0;self.session_started=time.monotonic();self.refresh_ui()
    def toggle(self):
        if self.running:self.stop()
        else:self.start()
    def start(self):
        if self.proc.state()!=QProcess.ProcessState.NotRunning:return
        if not self.demo and not shutil.which("parec"):
            self.guidance.setText("Audio tool missing: install libpulse.");return
        self.reset();self.error_text="";self.buffer.clear();self.last_audio=time.monotonic();self.running=True
        if not self.demo:
            args=["--raw","--format=s16le","--rate=48000","--channels=1","--latency-msec=40"]
            if self.devices.currentData():args.append("--device="+self.devices.currentData())
            self.proc.start("parec",args)
        self.primary.setText("Stop monitoring");self.status.setText("●  DEMO" if self.demo else "●  MIC ON");self.status.setStyleSheet("color:#55e6bd")
        self.calibrate.setEnabled(True);self.refresh_ui()
    def stop(self):
        self.running=False;self.buffer.clear()
        if self.proc.state()!=QProcess.ProcessState.NotRunning:
            self.proc.terminate()
            if not self.proc.waitForFinished(250):self.proc.kill();self.proc.waitForFinished(250)
        self.m.reset();self.primary.setText("Start monitoring");self.status.setText("○  MIC OFF");self.status.setStyleSheet("color:#96a7bc");self.calibrate.setEnabled(False)
        self.refresh_ui()
    def process_error(self,_):
        if self.running:
            self.error_text="Could not access the microphone. Check your device and audio permissions.";self.stop()
    def process_end(self,_code,_status):
        if self.running:
            detail=bytes(self.proc.readAllStandardError()).decode(errors="replace").strip().splitlines()
            self.error_text=("Audio input stopped: "+detail[-1][:140]) if detail else "Audio input stopped. Select a microphone and try again."
            self.stop()
    def on_audio(self):
        data=bytes(self.proc.readAllStandardOutput())
        if not self.running:return
        self.buffer.extend(data);self.last_audio=time.monotonic()
        frame=WINDOW*2
        while len(self.buffer)>=frame:
            block=bytes(self.buffer[:frame]);del self.buffer[:frame]
            self.consume(*pcm_levels(block))
    def consume(self,rms,peak):
        self.m.update(rms,peak);self.history.append(self.m.rms);self.samples+=1
        if self.m.rms>=self.m.limit:self.warning_time+=1
    def tick(self):
        if self.running:
            if self.demo:
                t=time.monotonic()-self.session_started
                rms=-39+13*math.sin(t*.63)+2*math.sin(t*5.5);self.consume(rms,min(-1,rms+9));self.last_audio=time.monotonic()
            elif time.monotonic()-self.last_audio>4:
                self.error_text="No microphone data received. Check the selected input and try again.";self.stop()
        self.refresh_ui()
    def refresh_ui(self):
        if self.running:
            c=COLORS[self.m.state];self.big.setText(f"{self.m.rms:.1f}  dBFS")
            self.big.setStyleSheet("font-size:43pt;font-weight:700;color:"+c);self.zone.setText(LABELS[self.m.state]);self.zone.setStyleSheet("font-size:19pt;font-weight:700;color:"+c)
            self.guidance.setText("Input clipping — turn down microphone gain." if self.m.clipping else ("No measurable signal. Check the microphone or mute switch." if self.samples>30 and self.m.rms<-85 else GUIDANCE[self.m.state]))
            self.peak.setText(f"{self.m.peak:.1f}");self.maximum.setText(f"{self.m.max_rms:.1f}");self.warning.setText(f"{100*self.warning_time/max(1,self.samples):.0f}%")
        else:
            self.big.setText("—  dBFS");self.big.setStyleSheet("font-size:43pt;font-weight:700;color:"+INK);self.zone.setText("Monitoring paused");self.zone.setStyleSheet("font-size:19pt;font-weight:700;color:"+MUTED)
            self.guidance.setText(self.error_text or "Press Start monitoring. No audio is saved.")
        self.meter.update();self.graph.update();self.overlay.refresh()
    def closeEvent(self,event):
        self.stop();self.overlay.close();event.accept()

def main():
    parser=argparse.ArgumentParser(description="QuietWatch microphone loudness monitor")
    parser.add_argument("--demo",action="store_true",help="Use simulated levels, never access the microphone")
    parser.add_argument("--screenshot",help=argparse.SUPPRESS)
    args=parser.parse_args()
    app=QApplication([sys.argv[0]]);app.setApplicationName("QuietWatch")
    w=MainWindow(args.demo);w.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__),"..","assets","quietwatch.svg")));w.show()
    if args.screenshot:
        if not args.demo:parser.error("--screenshot requires --demo")
        w.start()
        def capture():
            w.grab().save(args.screenshot);app.quit()
        QTimer.singleShot(3500,capture)
    return app.exec()
