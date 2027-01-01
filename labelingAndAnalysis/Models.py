from abc import ABC,abstractmethod
import random
import json
import numpy as np
from transformers import pipeline
import torch
import re
from google import genai
from google.genai import types
from tqdm import tqdm
import os
from dotenv import load_dotenv
from google import genai
from openai import OpenAI, OpenAIError
import anthropic
import httpx2

class Model(ABC):

  def __init__(self,prompt,aspects,modelName,experiments):
    self.aspectMap = {}
    self.aspects = aspects
    self.numAspects = len(aspects)
    for i in range(len(aspects)):
      self.aspectMap[i] = aspects[i]
    self.prompt = prompt
    self.ogPrompt = prompt
    self.curLog = None
    self.curLogName = None
    self.labeledLogs = {}
    self.name = modelName
    self.experiments = experiments
    self.participantInfo={}
    for exp in self.experiments:
      self.participantInfo[exp] = []

  @abstractmethod
  def labelCurLog(self):
    pass

  @abstractmethod
  def loadIn(self):
    pass

  def prepare(self,log,logName):
    self.curLog = log
    self.curLogName = logName
    self.labeledLogs[self.curLogName] = [np.zeros(self.numAspects).tolist() for v in range(len(self.curLog.markedChatArray))]
    self.participantInfo[self.curLog.exp].append(self.curLog.participantArray)

  def writeToFile(self,dir,fileName = None):
    self.labeledLogs["metadata"] = {"aspects":self.aspectMap,"prompt":self.prompt,"modelName":self.name,"experiments":self.experiments,"participantMatrix":{}}
    for exp in self.experiments:
      self.labeledLogs["metadata"]["participantMatrix"][exp] = [self.participantInfo[exp]]
    
    if fileName == None:
      with open(f"{dir}/{self.name}_labeledLogs.json", 'w') as file:
        json.dump(self.labeledLogs, file, indent=4)
      return f"{dir}/{self.name}_labeledLogs.json"
    else:
      with open(f"{dir}/{fileName}", 'w') as file:
        json.dump(self.labeledLogs, file, indent=4)
      return f"{dir}/{fileName}"

class TestingModel(Model):

    def __init__(self,prompt,aspects,modelName,experiments):
      super().__init__(prompt,aspects,modelName,experiments)

    def labelCurLog(self):
      for i in range(len(self.curLog.markedChatArray)):
        for j in range(self.numAspects):
          ranking = random.randint(1, 10)
          self.labeledLogs[self.curLogName][i][j] += ranking

    def loadIn(self):
      pass

    def prepare(self,log,logName):
      super().prepare(log,logName)

class FreeHFModel(Model):
    def __init__(self,prompt,aspects,modelName,experiments):
      super().__init__(prompt,aspects,modelName,experiments)
      self.pipe = None
      self.messages = None

    def labelCurLog(self):
      for i in tqdm(range(len(self.curLog.markedChatArray))):
        chat = self.curLog.markedChatArray[i]
        tries = 0
        while (True):
          current_messages = self.messages + [{"role": "user", "content": chat}]
          outputs = self.pipe(current_messages,max_new_tokens=256)
          answer = None
          try:
            answer = json.loads(re.findall(r"ANSWER_START(\[.*?\])ANSWER_END",outputs[0]["generated_text"][2]["content"])[0])
            if len(answer) != len(self.aspects):
              raise Exception("too much")
            break
          except:
            if tries >= 2:
              answer = np.zeros(len(self.aspects)).tolist()
            else:
              print("Bad Answer Trying Again")
              tries += 1
        torch.cuda.empty_cache()
        self.labeledLogs[self.curLogName][i] = answer

    def loadIn(self):
      self.pipe = pipeline("text-generation", model="meta-llama/Llama-3.2-3B-Instruct")

    def prepare(self,log,logName):
      super().prepare(log,logName)
      self.prompt = self.ogPrompt
      self.prompt = re.sub("CHAT_LOG_HERE","\n".join(log.markedChatArray), self.prompt)
      self.messages = [{"role":"system","content":self.prompt}]

# GEMINI BIG BOY MODEL
class GeminiModel(Model):
  """
  This class implements the Google Gemini AI API for inference on the experiment data. It depends on the below.
  pip install google-genai
  Models.py
  """
  def __init__(self,prompt,aspects,modelName,experiments,envPath,geminiModelID):
    super().__init__(prompt,aspects,modelName,experiments)
    self.envPath = envPath
    self.geminiModelID = geminiModelID

  def loadIn(self):
    load_dotenv(self.envPath,override=True)
    self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

  def labelCurLog(self):
    answer = None
    tries = 0
    while (True):
      try:
        response = self.client.models.generate_content(
            model=self.geminiModelID,
            config=types.GenerateContentConfig(
                system_instruction=self.prompt,
                thinking_config=types.ThinkingConfig(thinking_level="high"),
            ),
            contents="Output Your Ranknigs"
        )
        answer = [json.loads(v) for v in re.findall(r"ANSWER_START(\[.*?\])ANSWER_END",response.text)]
        if len(answer) != len(self.curLog.markedChatArray):
          print(len(self.curLog.markedChatArray))
          print(len(answer))
          raise Exception("length mismatch")
        break
      except Exception as e:
        if tries >= 5:
          print("An exception occurred:", e)
          print("-1 out response")
          answer = (np.zeros((len(self.curLog.chatArray),len(self.aspects))) - 1).tolist()
          break
        else:
          print("An exception occurred:", e)
          print("Trying Again")
          tries += 1
    self.labeledLogs[self.curLogName] = answer
    print("Finished Ranking CurLog")

  def prepare(self,log,logName):
    super().prepare(log,logName)
    self.prompt = self.ogPrompt
    self.prompt = re.sub("CHAT_LOG_HERE","\n".join(log.markedChatArray), self.prompt)

class OpenAIModel(Model):
  """
  This class implements the OpenAI API for inference on the experiment data using their GPT models. It depends on the below.
  pip install openai
  Models.py
  """
  def __init__(self,prompt,aspects,modelName,experiments,envPath,openAIModelID):
    super().__init__(prompt,aspects,modelName,experiments)
    self.envPath = envPath
    self.openAIModelID = openAIModelID

  def loadIn(self):
    load_dotenv(self.envPath,override=True)
    self.client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

  def labelCurLog(self):
    answer = None
    tries = 0
    while (True):
      try:
        response = self.client.responses.create(
            model=self.openAIModelID,
            instructions=self.prompt,
            reasoning={"effort": "high"},
            input="Output Your Rankings",
        )
        answer = [json.loads(v) for v in re.findall(r"ANSWER_START(\[.*?\])ANSWER_END",response.output_text)]
        if len(answer) != len(self.curLog.chatArray):
          print(len(self.curLog.chatArray))
          print(len(answer))
          raise Exception("length mismatch")
        break
      except Exception as e:
        if tries >= 5:
          print("An exception occurred:", e)
          print("-1 out response")
          answer = (np.zeros((len(self.curLog.chatArray),len(self.aspects))) - 1).tolist()
          break
        else:
          print("An exception occurred:", e)
          print("Trying Again")
          tries += 1
    self.labeledLogs[self.curLogName] = answer
    print("Finished Ranking CurLog")

  def prepare(self,log,logName):
    super().prepare(log,logName)
    self.prompt = self.ogPrompt
    self.prompt = re.sub("CHAT_LOG_HERE","\n".join(log.markedChatArray), self.prompt)

class AnthropicModel(Model):
  """
  This class implements the Anthropic API for experiment inference using Claude on the
  experiment data. It depends on the below:
  pip install anthropic
  pip install httpx2
  Models.py
  """
  def __init__(self,prompt,aspects,modelName,experiments,envPath,anthropicModelID):
    super().__init__(prompt,aspects,modelName,experiments)
    self.envPath = envPath
    self.anthropicModelID = anthropicModelID

  def loadIn(self):
    load_dotenv(self.envPath,override=True)
    self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], timeout = httpx2.Timeout(600))

  def labelCurLog(self):
    answer = None
    tries = 0
    while (True):
      try:
        response = self.client.messages.create(
            model=self.anthropicModelID,
            max_tokens=25000,
            system=self.prompt,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            messages=[
                {"role": "user", "content": "Output Your Rankings"}
            ],
        )
        text = next(block.text for block in response.content if block.type == "text")
        answer = [json.loads(v) for v in re.findall(r"ANSWER_START(\[.*?\])ANSWER_END",text)]
        if len(answer) != len(self.curLog.chatArray):
          print(len(self.curLog.chatArray))
          print(len(answer))
          raise Exception("length mismatch")
        break
      except Exception as e:
        if tries >= 5:
          print("An exception occurred:", e)
          print("-1 out response")
          answer = (np.zeros((len(self.curLog.chatArray),len(self.aspects))) - 1).tolist()
          break
        else:
          print("An exception occurred:", e)
          print("Trying Again")
          tries += 1
    self.labeledLogs[self.curLogName] = answer
    print("Finished Ranking CurLog")

  def prepare(self,log,logName):
    super().prepare(log,logName)
    self.prompt = self.ogPrompt
    self.prompt = re.sub("CHAT_LOG_HERE","\n".join(log.markedChatArray), self.prompt)