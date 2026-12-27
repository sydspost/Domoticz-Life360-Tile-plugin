# Domoticz-Life360-Tile-plugin
Domoticz - Tile plugin


This plugin collects the distance from your home to your Tile devices<br/>

Features
- Calculates distance between Tile Tracker and the location set in your Domoticz settings (Settings -> Settings -> System)
- Stores the distance in a distance device

Devices
- All Tile trackers should be supported, only tested Tile Mate

Configuration
- Create a Life360 account on www.life360.com, add a tile tracker</li>
- Open a browser, press F12 for devTools, navigate to tab "Network", filter on "Token"
- Log in to your Life360 account
- copy the value behind AccessToken in the parameter "AccessToken"
- Alter Minimum Distance in cm (default 2000cm ak 20m), the plugin polls your trackers frequenter when the distance between your home and tracker decreases. Minimum Distance prevents excessive api-calls when your tracker is near to your home
Read the complete story on https://www.sydspost.nl/index.php/2025/01/18/domoticz-plugin-for-tile-trackers/
The AccessToken can expire, is so, repeat above steps. Sadly enough the Life360 API doesn't support refresh of the token.

Requirements
- python 3.11.0 or later
- haversine library (https://pypi.org/project/haversine/)
- curl-cffi library (https://pypi.org/project/curl-cffi/)
- json library (https://pypi.org/project/jsons/)
- Life360 account
- Tile tracker

Installation
- cd ~/domoticz/plugins/
- git clone https://github.com/sydspost/Domoticz-Life360-Tile-plugin.git
- mv Domoticz-Life360-Tile-plugin Life360
- pip3 install -r Life360/requirements.txt
- chmod +x ./Life360/plugin.py
  
Life360 account
Create your Life360 account on www.life360.com
