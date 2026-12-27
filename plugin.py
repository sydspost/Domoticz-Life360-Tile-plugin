#!/usr/bin/python3 
#
# Life360 (Tile) 
#
# Author : Syds Post
# Version: 2.0.1
# Date   : 27-12-2026
#
"""
<plugin key="Life360" name="Life360" author="Syds Post" version="2.0.1" wikilink="https://www.sydspost.nl/index.php/2025/01/18/domoticz-plugin-for-tile-trackers/" externallink="https://www.life360.com/">
    <description>
        <h2>Tile</h2><br/>
        This plugin collects the distance from your home to your Tile devices<br/>
        <h3>Features</h3>
        <ul style="list-style-type:square">
            <li>Calculates distance between Tile Tracker and the location set in your Domoticz settings (Settings -> Settings -> System)</li>
            <li>Stores the distance in a distance device</li>
        </ul>
        <h3>Devices</h3>
        <ul style="list-style-type:square">
            <li>All Tile trackers should be supported</li>
        </ul>
        <h3>Configuration</h3>
        <ul style="list-style-type:square">
            <li>Create a Life360 account on www.life360.com, add a tile tracker</li>
            <li>Open a browser, press F12 for devTools, navigate to tab "Network", filter on "Token"</li>
            <li>Log in to your Life360 account</li>
            <li>copy the value behind AccessToken in the parameter "AccessToken"</li>
        </ul>
    </description>
    <params>
        <param field="Mode1" label="AccessToken" width="200px" required="true" password="true"/>
        <param field="Mode2" label="Minimum distance in cm" default="2000" width="200px" required="false"/>
        <param field="Mode6" label="Debug" width="150px">
            <options>
                <option label="None" value="0" default="true" />
                <option label="Python Only" value="2"/>
                <option label="Basic Debugging" value="62"/>
                <option label="Basic+Messages" value="126"/>
                <option label="Queue" value="128"/>
                <option label="Connections Only" value="16"/>
                <option label="Connections+Queue" value="144"/>
                <option label="All" value="-1"/>
            </options>
        </param>
    </params>
</plugin>
"""
import Domoticz as Domoticz
from haversine import haversine, Unit
import time
import json
import subprocess
import sys
import os
import tempfile

class BasePlugin:

    def __init__(self):
        self.process = None
        self.processStart = None
        self.stdoutFile = None
        self.stderrFile = None
        self.stdinFile = None

        self.homeLocation=()      # (lat, lon) of home address
        self.runCounter = 0       # times heartbeat executed
        self.maxRuns = 150        # initial max time handlethread is executed
        self.minDistance = 2000   # Minimum distance for less frequent observations
        self.timeout = 60
        self.stopping = False

    def onStart(self):
        Domoticz.Log("Life360 (Tile) plugin started")

        if Parameters["Mode6"] != "0":
            Domoticz.Debugging(int(Parameters["Mode6"]))
            Domoticz.Log("Debugger started, use 'telnet 0.0.0.0 4444' to connect")
            # DumpConfigToLog()
        
        # Set initial heartbeat & minDistance
        Domoticz.Heartbeat(6)
        if Parameters["Mode2"].isdigit():
            self.minDistance=int(Parameters["Mode2"])

        # Create icons if not existing
        if 'Life360' not in Images:
            try:
                Domoticz.Image(Filename='images.zip').Create()
            except:
                Domoticz.Log('Could not upload icons, images.zip not found in plugin file folder')
        
        # get home location out of Domoticz settings
        if not "Location" in Settings:
            Domoticz.Log("Location not set in Preferences")
            return False
        else:
            homeLocation = Settings["Location"].split(";")
            self.homeLocation = (float(homeLocation[0]), float(homeLocation[1]))
            Domoticz.Log("Home location :" + str(self.homeLocation))

        # Update Tile devices
        Domoticz.Log("Life360: eerste Tile-update starten")
        self.startUpdate()

    def onStop(self):
        Domoticz.Log("Life360 plugin stopping")

        self.stopping = True
        self.stopProcess()

        Domoticz.Log("Life360 plugin stopped")

    def onConnect(self, Connection, Status, Description):
        Domoticz.Log("onConnect called")

    def onMessage(self, Connection, Data):
        Domoticz.Log("onMessage called")

    def onCommand(self, DeviceID, Unit, Command, Level, Color):
        Domoticz.Log("onCommand called for Device " + str(DeviceID) + " Unit " + str(Unit) + ": Parameter '" + str(Command) + "', Level: " + str(Level))

    def onNotification(self, Name, Subject, Text, Status, Priority, Sound, ImageFile):
        Domoticz.Log("Notification: " + Name + "," + Subject + "," + Text + "," + Status + "," + str(Priority) + "," + Sound + "," + ImageFile)

    def onDisconnect(self, Connection):
        Domoticz.Log("onDisconnect called")

    def onHeartbeat(self):
        # Domoticz.Log("onHeartbeat called time="+str(time.time()) + "run : " + str(self.runCounter) + " maxRuns: " + str(self.maxRuns))
        if self.stopping:
            return

        # Controleer of het API-proces klaar is
        if self.process is not None:
            self.checkProcess()
            return

        self.runCounter+=1

        if self.runCounter < self.maxRuns:
            return

        self.runCounter=0
        self.startUpdate()

    def startUpdate(self):

        if self.stopping or self.process is not None:
            return

        try:
            script = os.path.join(
                Parameters["HomeFolder"],
                "life360.py"
            )

            self.stdinFile = tempfile.TemporaryFile(mode="w+t")
            self.stdoutFile = tempfile.TemporaryFile(mode="w+t")
            self.stderrFile = tempfile.TemporaryFile(mode="w+t")

            # AccessToken naar tijdelijk bestand
            self.stdinFile.write(Parameters["Mode1"] + "\n")
            self.stdinFile.seek(0)

            self.process = subprocess.Popen(
                [sys.executable, script],
                stdin=self.stdinFile,
                stdout=self.stdoutFile,
                stderr=self.stderrFile,
                text=True
            )

            self.processStart = time.monotonic()

            Domoticz.Debug("Life360: API-proces gestart")

        except Exception as error:
            Domoticz.Error(
                "Life360: starten mislukt: " + str(error)
            )
            self.stopProcess()

    def checkProcess(self):

        if self.process is None:
            return

        # Controleer eerst of proces klaar is
        returncode = self.process.poll()

        if returncode is None:

            elapsed = time.monotonic() - self.processStart

            if elapsed >= self.timeout:
                Domoticz.Error(
                    "Life360: API timeout na 60 seconden"
                )
                self.stopProcess()

            return

        try:
            self.stdoutFile.seek(0)
            output = self.stdoutFile.read()

            self.stderrFile.seek(0)
            error = self.stderrFile.read()

            self.stopProcess()

            if returncode != 0:
                Domoticz.Error(
                    "Life360: API-aanroep mislukt, exitcode " +
                    str(returncode) + ": " + error[:500]
                )
                return

            data = json.loads(output)

            if "error" in data:
                Domoticz.Error(
                    "Life360: " + str(data["error"])
                )
                return

            self.updateTiles(data)

        except Exception as error:
            Domoticz.Error(
                "Life360: verwerken API-resultaat mislukt: " +
                str(error)
            )
            self.stopProcess()

    def stopProcess(self):

        process = self.process
        self.process = None

        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()

                process.wait(timeout=5)

            except Exception as error:
                Domoticz.Error(
                    "Life360: proces stoppen mislukt: " +
                    str(error)
                )

            finally:
                if process.stdin is not None:
                    try:
                        process.stdin.close()
                    except Exception:
                        pass

        for file in (self.stdinFile, self.stdoutFile, self.stderrFile):
            if file is not None:
                try:
                    file.close()
                except Exception:
                    pass

        self.stdoutFile = None
        self.stderrFile = None
        self.stdinFile = None
        self.processStart = None

    def updateTiles(self, data):

        leastDistance = []

        try:
            tiles = data.get("devices", {}).get("data", {}).get("items", [])

            for tile in tiles:

                try:
                    deviceName = str(tile["deviceId"])[:25]

                    tileLocation = (
                        float(tile["latitude"]),
                        float(tile["longitude"])
                    )

                    distance = self.distance(tileLocation)

                    deviceFound = False

                    # Bestaand device zoeken
                    for Device in Devices:

                        if deviceName == Devices[Device].DeviceID:

                            Devices[Device].Update(
                                nValue=distance,
                                sValue=str(distance),
                                TimedOut=False
                            )

                            deviceFound = True
                            break

                    # Nieuw device aanmaken
                    if not deviceFound:

                        Domoticz.Device(
                            Name=deviceName,
                            DeviceID=deviceName,
                            TypeName="Distance",
                            Unit=len(Devices) + 1,
                            Type=243,
                            Subtype=27,
                            Switchtype=0,
                            Image=Images["Life360"].ID,
                            Used=1
                        ).Create()

                        for Device in Devices:

                            if deviceName == Devices[Device].DeviceID:

                                Devices[Device].Update(
                                    nValue=distance,
                                    sValue=str(distance),
                                    TimedOut=False
                                )
                                break

                        Domoticz.Log(
                            "Life360: Tile '" +
                            deviceName +
                            "' aangemaakt"
                        )

                    leastDistance.append(distance)

                    Domoticz.Log(
                        "Life360: Tile '" +
                        deviceName +
                        "' bijgewerkt. Locatie: " +
                        str(tileLocation) +
                        ", afstand: " +
                        str(distance) + " cm"
                    )

                except Exception as error:

                    Domoticz.Error(
                        "Life360: fout bij Tile " +
                        str(tile.get("deviceId", "onbekend")) +
                        ": " + str(error)
                    )

            if leastDistance:
                self.distanceInterval(min(leastDistance))

        except Exception as error:

            Domoticz.Error(
                "Life360: verwerken devices mislukt: " +
                str(error)
            )

    def distance(self, tileLocation):
       distanceMatrix = haversine(tileLocation, self.homeLocation, unit=Unit.METERS)

       return int(distanceMatrix*100)

    def distanceInterval(self, distance):
        # Domoticz.Log("Distance : "+ str(distance))
        if distance >= self.minDistance and distance < 10000:
            self.maxRuns = 1
        elif distance >= 10000 and distance < 50000:
            self.maxRuns = 10
        elif distance >= 50000 and distance < 100000:
            self.maxRuns = 60
        elif distance < self.minDistance or distance >= 100000:
            self.maxRuns = 150
        else:
            self.maxRuns = 150
        Domoticz.Log('maxRuns p/heartbeat set to: '+ str(self.maxRuns))

global _plugin
_plugin = BasePlugin()

def onStart():
    global _plugin
    _plugin.onStart()

def onStop():
    global _plugin
    _plugin.onStop()

def onConnect(Connection, Status, Description):
    global _plugin
    _plugin.onConnect(Connection, Status, Description)

def onMessage(Connection, Data):
    global _plugin
    _plugin.onMessage(Connection, Data)

def onCommand(DeviceID, Unit, Command, Level, Color):
    global _plugin
    _plugin.onCommand(DeviceID, Unit, Command, Level, Color)

def onNotification(Name, Subject, Text, Status, Priority, Sound, ImageFile):
    global _plugin
    _plugin.onNotification(Name, Subject, Text, Status, Priority, Sound, ImageFile)

def onDisconnect(Connection):
    global _plugin
    _plugin.onDisconnect(Connection)

def onHeartbeat():
    global _plugin
    _plugin.onHeartbeat()
