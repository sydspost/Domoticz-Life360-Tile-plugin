#!/usr/bin/python3 
#
# Life360 (Tile) 
#
# Author : Syds Post
# Version: 2.0.0
# Date   : 23-12-2026
#
"""
<plugin key="Life360" name="Life360" author="Syds Post" version="2.0.0" wikilink="http://https://www.sydspost.nl/index.php/2025/01/18/domoticz-plugin-for-tile-trackers/" externallink="https://www.life360.com/">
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
from curl_cffi import requests
from haversine import haversine, Unit
import time
import threading
import json
from datetime import datetime, timezone
import uuid
import subprocess
import sys

class BasePlugin:
    enabled = False
    homeLocation=()         # (lat, lon) of home address
    url=None                # url of Life360 API
    endpoint=None           # Life360 API's endpoint for tile devices
    headers={}              # Life360 API's headers
    runCounter=0            # # times heartbeat executed
    maxRuns=150             # initial max time handlethread is executed
    minDistance=2000        # Minimum distance for less frequent observations

    def __init__(self):
        self.url='https://api-cloudfront.life360.com'
        return

    def onStart(self):
        Domoticz.Log("Life360 (Tile) plugin started")
        leastDistance=[]
        distance=0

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

        # Get Tile devices
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    Parameters["HomeFolder"] + "life360.py"
                ],
                input=Parameters["Mode1"] + "\n",
                capture_output=True,
                text=True,
                timeout=60,
                check=True
            )

            data = json.loads(result.stdout)

            if "error" in data:
                Domoticz.Error(
                    "Life360: " + data["error"]
                )
                return

            tiles = data["devices"].get("data",[]).get("items",[])

            # Update or create devices
            for tile in tiles:
                deviceFound = False
                deviceName=tile["deviceId"][:25]
                tileLocation=(tile["latitude"], tile["longitude"])
                distance=self.distance(tileLocation)
                for Device in Devices:
                    if ((deviceName == Devices[Device].DeviceID)):
                        Devices[Device].Update(nValue=distance, sValue=str(distance), TimedOut=False)
                        deviceFound = True
                        leastDistance.append(distance)
                        Domoticz.Debug("onStart:Tile '" + deviceName + "', device updated. Location: " + str(tileLocation))
                        Domoticz.Log("onStart:Tile '" + deviceName + "', device updated. Location: " + str(tileLocation))

                if deviceFound == False:
                    Domoticz.Device(Name=deviceName, DeviceID=deviceName, TypeName="Distance", Unit=len(Devices)+1, Type=243, Subtype=27, Switchtype=0, Image=Images["life360"].ID, Used=1).Create()
                    for Device in Devices:
                        if ((deviceName == Devices[Device].DeviceID)):
                            Devices[Device].Update(nValue=distance, sValue=str(distance), TimedOut=False)
                            leastDistance.append(distance)
                    Domoticz.Debug("onStart:Tile '" + deviceName + "', device was not found, created.")
                    Domoticz.Log("onStart:Tile '" + deviceName + "', device updated.")
      
        except subprocess.TimeoutExpired:
            Domoticz.Error("Life360: API timeout")

        except subprocess.CalledProcessError as error:
            Domoticz.Error(
                "Life360: API-aanroep mislukt, exitcode " +
                str(error.returncode)
            )

        except Exception as error:
            Domoticz.Error(
                "Life360: " + type(error).__name__
            )

        if leastDistance:
            self.distanceInterval(min(leastDistance))

    def onStop(self):
        Domoticz.Log("onStop called")
        while (threading.active_count() > 1):
            time.sleep(1.0)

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
        self.runCounter+=1

        if self.runCounter <= self.maxRuns:
            return False

        self.runCounter=0

        # Create/Start update thread
        if hasattr(self, "updateThread"):
            if self.updateThread.is_alive():
                return
            else:
                self.updateThread = threading.Thread(name="TileUpdateThread", target=BasePlugin.handleThread, args=(self,))
                self.updateThread.start()

    def handleThread(self):
        leastDistance=[]
        distance=0

        # Get Tile devices
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    Parameters["HomeFolder"] + "life360.py"
                ],
                input=Parameters["Mode1"] + "\n",
                capture_output=True,
                text=True,
                timeout=60,
                check=True
            )

            data = json.loads(result.stdout)

            if "error" in data:
                Domoticz.Error(
                    "Life360: " + data["error"]
                )
                return

            tiles = data["devices"].get("data",[]).get("items",[])

            # Update or create devices
            for tile in tiles:
                deviceFound = False
                deviceName=tile["deviceId"][:25]
                tileLocation=(tile["latitude"], tile["longitude"])
                distance=self.distance(tileLocation)
                for Device in Devices:
                    if ((deviceName == Devices[Device].DeviceID)):
                        Devices[Device].Update(nValue=distance, sValue=str(distance), TimedOut=False)
                        deviceFound = True
                        leastDistance.append(distance)
                        Domoticz.Debug("onHeartbeat:Tile '" + deviceName + "', device updated. Location: " + str(tileLocation))
                        Domoticz.Log("onHeartbeat:Tile '" + deviceName + "', device updated. Location: " + str(tileLocation))

                if deviceFound == False:
                        Domoticz.Device(Name=deviceName, DeviceID=deviceName, TypeName="Distance", Unit=len(Devices)+1, Type=243, Subtype=27, Switchtype=0, Image=Images["life360"].ID, Used=1).Create()
                        for Device in Devices:
                            if ((deviceName == Devices[Device].DeviceID)):
                                Devices[Device].Update(nValue=distance, sValue=str(distance), TimedOut=False)
                                leastDistance.append(distance)
                                Domoticz.Debug("onHeartbeat:Tile '" + deviceName + "', device was not found, created.")
                                Domoticz.Log("onHeartbeat:Tile '" + deviceName + "', device created.")
        
        except subprocess.TimeoutExpired:
            Domoticz.Error("Life360: API timeout")

        except subprocess.CalledProcessError as error:
            Domoticz.Error(
                "Life360: API-aanroep mislukt, exitcode " +
                str(error.returncode)
            )

        except Exception as error:
            Domoticz.Error(
                "Life360: " + type(error).__name__
            )

        if leastDistance:
            self.distanceInterval(min(leastDistance))

    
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
        elif distance < self.minDistance or distance > 100000:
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

# Generic helper functions
def DumpConfigToLog():
    for x in Parameters:
        if Parameters[x] != "":
            Domoticz.Debug( "'" + x + "':'" + str(Parameters[x]) + "'")
    Domoticz.Debug("Device count: " + str(len(Devices)))
    for DeviceName in Devices:
        Device = Devices[DeviceName]
        Domoticz.Debug("Device ID:       '" + str(Device.DeviceID) + "'")
        Domoticz.Debug("--->Unit Count:      '" + str(Device.Unit) + "'")
        for UnitNo in Device.Unit:
            Unit = Device.Unit[UnitNo]
            Domoticz.Debug("--->Unit:           " + str(UnitNo))
            Domoticz.Debug("--->Unit Name:     '" + Unit.Name + "'")
            Domoticz.Debug("--->Unit nValue:    " + str(Unit.nValue))
            Domoticz.Debug("--->Unit sValue:   '" + Unit.sValue + "'")
            Domoticz.Debug("--->Unit LastLevel: " + str(Unit.LastLevel))
    return
