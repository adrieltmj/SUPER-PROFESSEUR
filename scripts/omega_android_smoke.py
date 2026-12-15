"""Install and exercise the actual debug APK on an isolated CI emulator."""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PACKAGE="org.superprofesseur.local"
def adb(*args):
    return subprocess.check_output(["adb",*args],stderr=subprocess.STDOUT,timeout=45).decode("utf-8",errors="replace")
def tree():
    adb("shell","uiautomator","dump","/sdcard/omega-ui.xml")
    return ET.fromstring(adb("shell","cat","/sdcard/omega-ui.xml"))
def find(label):
    for _ in range(8):
        for n in tree().iter("node"):
            if n.get("text")==label or n.get("content-desc")==label:
                coords=list(map(int,re.findall(r"\d+",n.get("bounds",""))))
                if len(coords)==4 and coords[0]<coords[2] and coords[1]<coords[3]:return coords
        time.sleep(.5)
    raise AssertionError("Missing UI element: "+label)
def tap(label):
    x,y,X,Y=find(label)
    adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))
    time.sleep(.5)
def run(apk):
    adb("install","-r",apk)
    adb("shell","am","start","-W","-n",PACKAGE+"/.MainActivity")
    find("SUPER PROFESSEUR")
    tap("Professeur")
    find("Le professeur")
    tap("Ex. Calcule 12 × 3")
    adb("shell","input","text","12+3")
    adb("shell","input","keyevent","4")
    tap("Envoyer")
    for _ in range(8):
        if any("Professeur : 15" in n.get("text","") for n in tree().iter("node")):break
        time.sleep(.5)
    else:raise AssertionError("Local professor did not display the expected sum")
    assert PACKAGE in adb("shell","dumpsys","activity","activities")
    print("Actual APK installation, launch and local professor UI smoke passed.")
if __name__=="__main__":run(sys.argv[1])
