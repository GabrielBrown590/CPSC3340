import json, serial, time
import pygame
from pathlib import Path




#startup
#-------
ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=0.05)

#pygame initialization
pygame.init()
screen = pygame.display.set_mode(0,0, pygame.FULLSCREEN)
pygame.mouse.set_visible(False)
clock = pygame.time.Clock()

COLORS = {"night":"#1A1614",
          "paper":"#EFE6D8",
          "ash":"#8C8279",
          "ember":"#E07A5F",
          "tide":"#7FA3B8",
          "gold":"#F2C98A"
          }

#file & fonts handling
FILENAME = "heartRatelog.json"
FONTS = Path(__file__).parent / "fonts"
warmFont = pygame.font.Font(FONTS / "EBGaramond-Regular.ttf", 48)
coldFont = pygame.font.Font(FONTS / "IBMPlexMono-Regular.ttf", 48)

#save log as dictionary
log = {}
with open(FILENAME, "a") as logFile:
    log = json.load(logFile)
numRythms = len(log)

#log structure:
#{"1":{name:"Gabriel", bpm:85}
#{"2":{name:"Lora", bpm:104}} ...
#}
#
#  
#----------


def readHeartRate():
    return int(ser.readline().decode("ascii", errors="ignore"))

def writeRhythm(bpm):
    ser.write(bpm.to_bytes(2,byteorder ="big"))

def goToNextRhym():
    global curRhym, curRhymStartTime
    curRhym += 1
    curRhymStartTime = time.time()
    writeRhythm(log[curRhym].bpm)
    
def endInteraction():
    global curRhym
    #TODO print the heartrate info
    while readHeartRate() > 5:
        time.sleep(0.5)
    curRhym = 0

def customQuit():
    global curRhym
    pygame.quit()
    curRhym = -1



#Main Loop
curRhym = 0
while curRhym >= 0:
    #pygame stuff
    #-------------------------
    #make sure you can quit
    for event in pygame.event.get():
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            customQuit()
            continue

    #cap framerate
    clock.tick(60)

    #drawing a frame
    screen.fill(COLORS["night"])
    #-------------------------
    
    #read heartrate 
    curHeartRate = readHeartRate()

    #check if we need to begin an interaction
    if not curRhym == 0 and curHeartRate > 5:
        interactionStartTime = time.time()
        goToNextRhym()
    #elif curRhym == 0:
        

    #we've got an interaction going
    if curRhym > 0:
        if time.time()-curRhymStartTime > 3:
            if curRhym < numRythms:
                goToNextRhym()
            else:
                endInteraction()

    