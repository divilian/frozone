import pandas as pd
import numpy as np
import seaborn as sns
from ChatLogHelpers import *
import json
import math
from pathlib import Path
import matplotlib.pyplot as plt

def getParticipantData(frame,data):
  returnMe = {}
  for model in data['metadata']["models"]:
    returnMe[model] = {}
    for exp in data[model].keys():
      returnMe[model][exp] = []
      for log in frame.getLogs(0,frame.len,exp):
        returnMe[model][exp].append(log.participantArray)
  return returnMe

def pairParticipantData(data,participantData):
  for model in data['metadata']["models"]:
    for exp in data[model].keys():
      for i in range(len(data[model][exp])):
        temp = data[model][exp][i]
        data[model][exp][i] = {}
        data[model][exp][i]["rankings"] = temp
        data[model][exp][i]["participants"] = participantData[model][exp][i]
  return data

frame = FileFrame("/content/drive/MyDrive/Frozone_Data_Use",FCHUdir="FCHU",CCHUdir="CCHU")
data = None
with open("/content/drive/MyDrive/Overall.json","r") as f:
  data = json.loads(f.read())
participantData = getParticipantData(frame,data)
data = pairParticipantData(data,participantData)

with open("data.json", "w", encoding="utf-8") as file:
  json.dump(data, file, ensure_ascii=False, indent=4)