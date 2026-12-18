import json, serial, time, math, random
import pygame
from pathlib import Path
from escpos.printer import Usb, Serial
from PIL import Image, ImageDraw, ImageFont
import threading #needed to multithread the printing
import sys #needed to connect to the printer
from statistics import median





#startup
#-------
TESTING_MODE = False

#open serial port
ser = None
if not TESTING_MODE:
    PORT = "COM4" if sys.platform == "win32" else "/dev/ttyUSB0"
    ser = serial.Serial(PORT, 9600, timeout=0.01)
    time.sleep(2)              # let the ESP32 finish rebooting
    ser.reset_input_buffer()   # throw away whatever it printed

#pygame initialization
pygame.init()
screen = pygame.display.set_mode((0,0), pygame.FULLSCREEN)
pygame.mouse.set_visible(False)
clock = pygame.time.Clock()

COLORS = {"night":"#1A1614",
          "paper":"#EFE6D8",
          "ash":"#8C8279",
          "ember":"#E07A5F",
          "tide":"#7FA3B8",
          "gold":"#F2C98A"
          }

#create edge gradient
def makeEdgeFade(width):
    h = screen.get_height()
    fade = pygame.Surface((width, h), pygame.SRCALPHA)
    night = pygame.Color(COLORS["night"])
    for x in range(width):
        alpha = int(255 * (1 - x / width))   # solid at the left, clear at the right
        pygame.draw.line(fade, (night.r, night.g, night.b, alpha), (x, 0), (x, h))
    return fade

EDGE_FADE = makeEdgeFade(screen.get_width() // 4)

#file & fonts handling
LOGFILE = Path(__file__).parent / "heartRatelog.jsonl"
FONTS = Path(__file__).parent / "fonts"
warmFont = pygame.font.Font(FONTS / "EBGaramond-Regular.ttf", 48)
smallerwarmFont = pygame.font.Font(FONTS / "EBGaramond-Regular.ttf", 42)
coldFont = pygame.font.Font(FONTS / "IBMPlexMono-Regular.ttf", 48)
tinyColdFont = pygame.font.Font(FONTS / "IBMPlexMono-Regular.ttf", 20)

#load and save log as dictionary
def saveVisitor(entry):
    with open(LOGFILE, "a") as f:
        #make sure there is a \n character at end of file(otherwise weird things happen)
        if LOGFILE.stat().st_size > 0 and not LOGFILE.read_text().endswith("\n"):
            f.write("\n")
        #write user's log
        f.write(json.dumps(entry) + "\n")

def loadLog():
    entries = []
    if LOGFILE.exists():
        with open(LOGFILE) as f:
            for line in f:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    pass    # skip a damaged line
    return entries
log = loadLog()
#log structure:
#{"1":{name:"x-y-z", bpm:85}
#{"2":{name:"z-y-x", bpm:104}} ...
#}

#render text
TEXT = {
    "allurers":[
        warmFont.render("Find Your Heartbeat Twin", True, COLORS["paper"]),
        warmFont.render("Rest Your Hand on the Handprint to Begin", True, COLORS["paper"]),
        warmFont.render("Keep Still, It Takes a Moment to Hear Your Heart", True, COLORS["paper"]),    ],
    "openings":[
    smallerwarmFont.render("Studies have found that the heartbeats of potential friends often fall into step", True, COLORS["paper"]),
    smallerwarmFont.render("Let's find the heartbeat that keeps time most like yours", True, COLORS["paper"])],
    "stage1.5Text":smallerwarmFont.render("Listening...", True, COLORS["paper"]),
    "stage5Text":[warmFont.render("Your heartbeat twin was found", True, COLORS["paper"]),
                  warmFont.render("here's their heartbeat:", True, COLORS["paper"])],
    "stage6Text":[tinyColdFont.render("Your heartbeat diagram", True, COLORS["paper"]),
                  tinyColdFont.render("Your heartbeat twin's heartbeat diagram", True, COLORS["paper"])]
}

#----------

numValidContinuousBeats = 0
lastIBI = 0 # last interval we kept
rejectsInARow = 0
prevBeatIBI = 0 # interval of the last valid beat, used to check the rhythm is steady
lastSteadyBeat = time.time() # when we last saw a beat that matched the rhythm
def readHeartRate():
    global curHeartRate, userIntervals, stage, numValidContinuousBeats,userHandOffPlate, lastIBI, rejectsInARow, prevBeatIBI, lastSteadyBeat
    while ser.in_waiting:
        try:
            serLine = ser.readline().decode("ascii", errors="ignore").strip().split(" ")
            if int(serLine[0]) == 0:              # ESP32 says: no beats for 3 s
                userHandOffPlate = True
                numValidContinuousBeats = 0
                curHeartRate = 0
                prevBeatIBI = 0
                continue

            ibi = int(serLine[1])
            beatBPM = 60000 / ibi if ibi > 0 else 0   # BPM from this one beat

            if 40 < beatBPM < 180:                    # valid heartbeat
                # only count beats that keep a steady rhythm (noise is irregular)
                if prevBeatIBI and abs(ibi - prevBeatIBI) <= 0.25 * prevBeatIBI:
                    numValidContinuousBeats += 1
                    lastSteadyBeat = time.time()
                else:
                    numValidContinuousBeats = 1
                prevBeatIBI = ibi

                curHeartRate = round(beatBPM)
                if stage == 1 or stage == 1.5:
                    jumpy = lastIBI > 0 and abs(ibi - lastIBI) > 0.3 * lastIBI
                    if jumpy and rejectsInARow < 3:
                        rejectsInARow += 1
                    else:
                        rejectsInARow = 0
                        lastIBI = ibi
                        for i in range(len(userIntervals)):
                            if userIntervals[i] == 0:
                                userIntervals[i] = ibi
                                break
            else:
                numValidContinuousBeats = 0


        except (ValueError, IndexError): #bad sensor data
            return


def draw_centered_lines(screen, lines, center_y, gap=10):
    total = sum(s.get_height() for s in lines) + gap * (len(lines) - 1)
    y = center_y - total // 2
    for s in lines:
        rect = s.get_rect(midtop=(screen.get_width() // 2, y))
        screen.blit(s, rect)
        y += s.get_height() + gap


FADE = 1.5   # seconds to fade in or out
SHOW = 8     # seconds each message lasts, fades included

def fadeAlpha(elapsed, duration, fade=FADE):
    if elapsed < fade:
        a = elapsed / fade                    # fading in
    elif elapsed > duration - fade:
        a = (duration - elapsed) / fade       # fading out
    else:
        a = 1                                 # fully visible
    return int(255 * max(0, min(1, a)))

def nextEnticer():
    global currentEnticerNum, timeOfLastEnticingMessage, currentEnticingMessage
    if currentEnticerNum < len(TEXT["allurers"])-1:
        currentEnticerNum += 1
    else:
        currentEnticerNum = 0
    timeOfLastEnticingMessage = time.time()
    currentEnticingMessage = TEXT["allurers"][currentEnticerNum]

#wave stuff
#-----------------------------
HISTORY_LEN = 240
AMPLITUDE = 100
userHistory = [0]* HISTORY_LEN
otherHistory = [0]* HISTORY_LEN
def drawOtherWave(bpm, yBaseLine, offset,a=1):
    global otherHistory
    otherHistory = createWave(bpm, offset, otherHistory)
    pygame.draw.lines(screen, fadedColor("tide",a),False,histToPoints(otherHistory, yBaseLine),2)

def drawUserWave(bpm, yBaseLine, offset,a=1):
    global userHistory
    userHistory = createWave(bpm, offset, userHistory)
    pygame.draw.lines(screen, fadedColor("ember",a),False,histToPoints(userHistory, yBaseLine),2)

#takes a bpm and offset and returns a history
def createWave(bpm, offset, history):
    #if createwave gets sent bad data
    if bpm <= 0:
        return history

    period = 60/bpm
    secondsIntoBeat = (time.time()-offset)%period
    phase = secondsIntoBeat / period
    for i in range(HISTORY_LEN-1):
        history[i] = history[i+1]
    history[-1] = beatShape(phase)
    return history

#takes a history array and turns it into points to be plotted
def histToPoints(history, yBaseLine):
    pointReturn = [0]*HISTORY_LEN
    for i in range(HISTORY_LEN):
        pointReturn[i] = ((screen.get_width()/(HISTORY_LEN-1))*i, yBaseLine-history[i] * AMPLITUDE)
    return pointReturn

#returns the y value given an x value of a heartbeat
def beatShape(phase):
    spike = math.exp(-((phase - 0.12) / 0.05) ** 2)
    dip   = -0.3 * math.exp(-((phase - 0.21) / 0.04) ** 2)
    hump  = 0.15 * math.exp(-((phase - 0.42) / 0.08) ** 2)
    return spike + dip + hump

#keeps track of what the last beat number was, if the current beat number < to the last one, send a thump
previousBeat = -1
def checkThump(bpm, offset):
    global previousBeat

    #if checkthump gets sent bad data
    if bpm <= 0:
        return

    period = 60/bpm
    curBeat = (time.time()-offset) // period
    if curBeat > previousBeat:
        previousBeat = curBeat
        if not TESTING_MODE:
            ser.write(b"T")

#helper that returns a color faded by a%(0-1)
def fadedColor(name, a):
    return pygame.Color(COLORS["night"]).lerp(pygame.Color(COLORS[name]), a)

#----------------------------------------

#diagram stuff
#---------------
def bloomPoints(intervals, cx, cy, scale=0.075, k=0.5, smooth=8, maxR = None):
    intervals = cleanIntervals(intervals) #clean intervals for data recorded before cleaning
    n = len(intervals)
    mean = sum(intervals) / n
    baseR = mean * scale                                   # overall size from tempo
    radii = [baseR + (iv - mean) * k for iv in intervals]  # one spoke per beat
    radii = [max(r, baseR * 0.2) for r in radii]   # no spoke shrinks past the centre
    if maxR and max(radii) > maxR:                          # shrink the whole bloom to fit
        shrink = maxR / max(radii)
        radii = [r * shrink for r in radii]

    tips = []
    for i, r in enumerate(radii):
        angle = -math.pi / 2 + 2 * math.pi * i / n         # start at the top
        tips.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))

    outline = []
    for j in range(n * smooth):
        t = j / smooth                                     # position between spokes
        i, f = int(t), t - int(t)
        f = (1 - math.cos(f * math.pi)) / 2                # ease between neighbours
        r = radii[i] * (1 - f) + radii[(i + 1) % n] * f
        angle = -math.pi / 2 + 2 * math.pi * t / n
        outline.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))

    return tips, outline
def drawBloom(intervals, x, y, color, a, scale = 0.2, k = 1.2):
    tips, outline = bloomPoints(intervals, x, y, scale, k)
    for i in tips:
        pygame.draw.line(screen, fadedColor(color,0.3 * a), (x,y), i)
    pygame.draw.aalines(screen, fadedColor(color, 0.3*a), True, outline)


def makeReceipt(visitorBpm, userIntervals, twin):
    W = 384                                         # 58 mm paper
    H = 520
    img = Image.new("1", (W, H), 1)                 # black and white, white background
    d = ImageDraw.Draw(img)
    serif = ImageFont.truetype(str(FONTS / "EBGaramond-Regular.ttf"), 30)
    mono  = ImageFont.truetype(str(FONTS / "IBMPlexMono-Regular.ttf"), 18)
    small = ImageFont.truetype(str(FONTS / "IBMPlexMono-Regular.ttf"), 16)

    d.text((W / 2, 20), "Heartbeat Twin", font=serif, fill=0, anchor="mt")

    # each bloom gets its own box: centred at BLOOM_Y, never bigger than MAX_R
    BLOOM_Y = 160
    MAX_R = 70                                      # 70 px radius -> box from y 90 to 230
    blooms = ((W * 0.27, userIntervals, "YOU"),
              (W * 0.73, twin["intervals"], f"TWIN #{twin['id']}"))

    for cx, iv, label in blooms:
        tips, outline = bloomPoints(iv, cx, BLOOM_Y, scale=0.1, k=0.6, maxR=MAX_R)
        for t in tips:
            d.line([(cx, BLOOM_Y), t], fill=0, width=1)
        d.line(outline + [outline[0]], fill=0, width=2)
        d.text((cx, BLOOM_Y + MAX_R + 12), label, font=small, fill=0, anchor="mt")

    # text starts below the labels, so nothing can overlap
    y = BLOOM_Y + MAX_R + 50
    d.text((20, y),      f"YOUR HEART     {visitorBpm} BPM", font=mono, fill=0)
    d.text((20, y + 30), f"YOUR TWIN      #{twin['id']}  {twin['bpm']} BPM", font=mono, fill=0)
    d.text((20, y + 60), f"{abs(visitorBpm - twin['bpm'])} beats per minute apart", font=mono, fill=0)
    d.text((W / 2, y + 110), "After Konvalinka et al. 2011", font=mono, fill=0, anchor="mt")
    return img
def cleanIntervals(intervals, tolerance=0.2):
    m = median(intervals)
    return [iv if abs(iv - m) <= tolerance * m else round(m) for iv in intervals]
import threading

def connectPrinter():
    if sys.platform == "win32":
        from escpos.printer import Win32Raw
        return Win32Raw("Generic / Text Only")       # must exactly match the name in Settings
    return Usb(0x0416, 0x5011, in_ep=0x81, out_ep=0x03)

def printReceipt(visitorBpm, userIntervals, twin):
    img = makeReceipt(visitorBpm, userIntervals, twin)
    try:
        p = connectPrinter()
        p.image(img)
        p.ln(6)                                 # extra blank paper so the receipt clears the tear bar
        p.close()                               # ends the job so it actually prints
    except Exception as e:
        print("Print failed:", e)
        img.save(Path(__file__).parent / "receipt_failed.png")          # so you can still see what it would have printed

userHandOffPlate = True
def resetForNextUser():
    global timeOfLastEnticingMessage, stage, log,curHeartRate, userIntervals,\
    textRenderedStage3, textRenderedStage2,textRenderedStage4,\
    userHistory, otherHistory, previousBeat, numValidContinuousBeats, userHandOffPlate, \
    lastIBI, rejectsInARow, prevBeatIBI

    #save user to log
    logEntry = {"id":max(e["id"] for e in log) + 1,"intervals":list(userIntervals), "bpm":visitorBPM}
    log.append(logEntry)
    saveVisitor(logEntry)

    #reset stage vars
    lastIBI = 0
    rejectsInARow = 0
    prevBeatIBI = 0
    numValidContinuousBeats = 0
    userIntervals = [0]* 16
    timeOfLastEnticingMessage = time.time()
    stage = 0
    textRenderedStage3 = textRenderedStage2 = textRenderedStage4 = False
    userHistory = [0]*HISTORY_LEN
    otherHistory = [0]*HISTORY_LEN
    previousBeat = -1

    #after we finish we dont want to start again until user has actually left
    userHandOffPlate = False


def customQuit():
    global stage
    stage = -1

#stage 0 setup
#start enticing messages
timeOfLastEnticingMessage = time.time()
currentEnticerNum = -1
currentEnticingMessage = ""
nextEnticer()

#stage 4 setup
mostSimEntry = log[0] #entry in log of most similar heartbeat
textRenderedStage4 = False

#stage 3 setup
mostDifEntry = log[0] #entry in log of most different heartbeat
textRenderedStage3 = False

#stage 2 setup
wavestart = time.time()
textRenderedStage2=False
STAGELEN = 10 #10 seconds per stage


#stage 1 setup
interactionStartTime = 0
stage1Length = 10
visitorBPM=0

#Main Loop
stage = 0
curHeartRate = 0
userIntervals = [0]* 16
while stage >= 0:
    #pygame stuff
    #-------------------------
    #make sure you can quit
    for event in pygame.event.get():
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            customQuit()
            continue
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and TESTING_MODE:
            userIntervals = [round(random.gauss(667, 25)) for _ in range(16)]
            if curHeartRate == 0:
                curHeartRate = 90
                visitorBPM = 90
            else:
                curHeartRate = 0
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_RIGHT and TESTING_MODE:
            stage=int(stage + 1)
    #cap framerate
    clock.tick(60)

    #drawing a frame
    screen.fill(COLORS["night"])
    #-------------------------

    #read heartrate if not in testing mode
    if not TESTING_MODE:
        readHeartRate()
        # no steady heartbeat for 3 seconds = nobody's hand is on the plate
        if time.time() - lastSteadyBeat > 3:
            curHeartRate = 0
            userHandOffPlate = True
            numValidContinuousBeats = 0
    #stage 0, entice user
    if stage == 0:
        #check if we need to begin an interaction (3 steady beats in a row)
        if numValidContinuousBeats >= 3 and userHandOffPlate:
            interactionStartTime = time.time()
            stage = 1
        #otherwise see if we need to change the enticing message
        elif time.time()-timeOfLastEnticingMessage > 8:
            nextEnticer()
        else:
            currentEnticingMessage.set_alpha(fadeAlpha(time.time()-timeOfLastEnticingMessage, SHOW))
            draw_centered_lines(screen, [currentEnticingMessage], screen.get_height()//2)
    #stage 1, show intro lines
    elif stage == 1:
        for i in TEXT["openings"]:
            i.set_alpha(fadeAlpha(time.time()-interactionStartTime, stage1Length))
        draw_centered_lines(screen,TEXT["openings"], screen.get_height() // 2)

        if curHeartRate == 0: #user left
            stage = 0
            lastIBI = 0
            rejectsInARow = 0

            userIntervals = [0] * 16
            timeOfLastEnticingMessage = time.time()
        elif time.time()-stage1Length-interactionStartTime >= 0 and 0 in userIntervals:
            stage = 1.5
            previousBeat = -1
            wavestart = time.time()

        #Go to next stage
        if time.time()-stage1Length-interactionStartTime >= 0 and 0 not in userIntervals:
            stage = 2
            wavestart = time.time()
            previousBeat = -1
            userIntervals = cleanIntervals(userIntervals)
            visitorBPM = round(60000 / median(userIntervals))
    #end of stage 1
    #stage 1.5, only if we still need to take more readings
    elif stage == 1.5:
        a = min(1, (time.time() - wavestart) / FADE)
        TEXT["stage1.5Text"].set_alpha(int(a*255))
        draw_centered_lines(screen, [TEXT["stage1.5Text"]], screen.get_height() // 2)
        if curHeartRate == 0: #user left
            stage = 0
            lastIBI = 0
            rejectsInARow = 0

            userIntervals = [0] * 16
            timeOfLastEnticingMessage = time.time()
        elif 0 not in userIntervals:
            stage = 2
            wavestart = time.time()
            previousBeat = -1
            userIntervals = cleanIntervals(userIntervals)
            visitorBPM = round(60000 / median(userIntervals))
    #stage 2, draw prev heartbeat
    elif stage == 2:
        #render the text on stage load
        if not textRenderedStage2:
            yourHeartbeatText=tinyColdFont.render("Your Heartbeat: " + str(visitorBPM), True, COLORS["ember"])
            prevHeartbeatText=tinyColdFont.render("Previous User's heartbeat: " +str(log[-1]["bpm"]), True, COLORS["tide"])
            textRenderedStage2 = True

        #draw the text and waves and edge fade. Waves get faded, text does not
        a= fadeAlpha(time.time()-wavestart, STAGELEN)/255
        drawUserWave(visitorBPM,screen.get_height() // 3, wavestart)
        drawOtherWave(log[-1]["bpm"],(screen.get_height() // 3)*2,wavestart, a)
        screen.blit(EDGE_FADE, (0,0))

        screen.blit(yourHeartbeatText,yourHeartbeatText.get_rect(midtop=(screen.get_width() // 5, screen.get_height() // 10)))
        screen.blit(prevHeartbeatText,prevHeartbeatText.get_rect(midtop=(screen.get_width() * (4/5), screen.get_height() * (9/10) )))

        checkThump(log[-1]["bpm"],wavestart)

        #Go to next stage
        if(time.time()-wavestart > STAGELEN):
            stage = 3
            otherHistory = [0]*HISTORY_LEN # reset history so line doesnt continue
            previousBeat = -1 #reset previous beat to keep thumps in line
            for i in log:
                if abs(visitorBPM - i["bpm"]) > abs(visitorBPM - mostDifEntry["bpm"]):
                    mostDifEntry = i
            wavestart = time.time()
    #end of stage 2
    #stage 3 most different heartbeat
    elif stage == 3:
        if not textRenderedStage3:
            yourHeartbeatText=tinyColdFont.render("Your Heartbeat: " + str(visitorBPM), True, COLORS["ember"])
            prevHeartbeatText=tinyColdFont.render("Most Different Heartbeat: " +str(mostDifEntry["bpm"]), True, COLORS["tide"])
            textRenderedStage3 = True

        #draw the text and waves and edge fade. Waves get faded, text does not
        a= fadeAlpha(time.time()-wavestart, STAGELEN)/255
        drawUserWave(visitorBPM,screen.get_height() // 3, wavestart)
        drawOtherWave(mostDifEntry["bpm"],(screen.get_height() // 3)*2,wavestart,a)
        screen.blit(EDGE_FADE, (0,0))

        screen.blit(yourHeartbeatText,yourHeartbeatText.get_rect(midtop=(screen.get_width() // 5, screen.get_height() // 10)))
        screen.blit(prevHeartbeatText,prevHeartbeatText.get_rect(midtop=(screen.get_width() * (4/5), screen.get_height() * (9/10) )))

        #check to see if we need to thump
        checkThump(mostDifEntry["bpm"],wavestart)

                #Go to next stage
        if(time.time()-wavestart > STAGELEN):
            stage = 4
            otherHistory = [0]*HISTORY_LEN # reset history so line doesnt continue
            previousBeat = -1 #reset previous beat to keep thumps in line
            for i in log:
                if abs(visitorBPM - i["bpm"]) < abs(visitorBPM - mostSimEntry["bpm"]):
                    mostSimEntry = i
            wavestart = time.time()
    #end of stage 3
    #stage 4, introduce user to heartbeat twin
    elif stage == 4:
        for i in TEXT["stage5Text"]:
            i.set_alpha(fadeAlpha(time.time()-wavestart, 6))
        draw_centered_lines(screen,TEXT["stage5Text"], screen.get_height() // 2)

        if(time.time()-wavestart > 6):
                    stage = 5
                    wavestart = time.time()
    #end of stage 4
    #stage 5, most similar heartbeat
    elif stage == 5:
        if not textRenderedStage4:
            yourHeartbeatText=tinyColdFont.render("Your Heartbeat: " + str(visitorBPM), True, COLORS["ember"])
            prevHeartbeatText=tinyColdFont.render("Most Similar Heartbeat: " +str(mostSimEntry["bpm"]), True, COLORS["tide"])
            textRenderedStage4 = True

        #draw the text and waves and edge fade. Waves get faded, text does not
        elapsed = time.time() - wavestart
        a = fadeAlpha(elapsed, STAGELEN) / 255
        aOut = max(0, min(1, (STAGELEN - elapsed) / FADE))
        drawUserWave(visitorBPM, screen.get_height() // 3, wavestart, aOut)
        drawOtherWave(mostSimEntry["bpm"], (screen.get_height() // 3) * 2, wavestart, a)
        screen.blit(EDGE_FADE, (0,0))

        yourHeartbeatText.set_alpha(int(aOut * 255))
        prevHeartbeatText.set_alpha(int(a * 255))
        screen.blit(yourHeartbeatText,yourHeartbeatText.get_rect(midtop=(screen.get_width() // 5, screen.get_height() // 10)))
        screen.blit(prevHeartbeatText,prevHeartbeatText.get_rect(midtop=(screen.get_width() * (4/5), screen.get_height() * (9/10) )))

        #check to see if we need to thump
        checkThump(mostSimEntry["bpm"],wavestart)

        if(time.time()-wavestart > STAGELEN):
                    threading.Thread(target=printReceipt, args=(visitorBPM, list(userIntervals), mostSimEntry), daemon=True).start() #multithread to make sure it doesnt freeze us
                    stage = 6
                    wavestart = time.time()
    #end of stage 5
    #stage 6, show twin info
    elif stage == 6:
        #a controls the fading in of the graphs and text
        a = min(1, (time.time() - wavestart) / FADE)
        drawBloom(userIntervals, screen.get_width()/3, screen.get_height()/2, "ember", a)
        drawBloom(mostSimEntry["intervals"], 2*screen.get_width()/3, screen.get_height()/2, "tide", a)
        for label in TEXT["stage6Text"]:
                    label.set_alpha(int(a * 255))
        screen.blit(TEXT["stage6Text"][0],TEXT["stage6Text"][0].get_rect(midtop=(screen.get_width() * (1/3), screen.get_height() * (4/5) )))
        screen.blit(TEXT["stage6Text"][1],TEXT["stage6Text"][1].get_rect(midtop=(screen.get_width() * (2/3), screen.get_height() * (4/5) )))
        if time.time()-wavestart > 10:
            resetForNextUser()

    #display pygame drawings
    pygame.display.flip()
pygame.quit()