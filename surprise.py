import random,re,webbrowser
from pathlib import Path

def videos(path):
    try:lines=path.read_text(encoding='utf-8-sig').splitlines()
    except (OSError,UnicodeError):return []
    ids=[]
    for line in lines:
        m=re.fullmatch(r'https://(?:(?:www\.|m\.)?youtube\.com/(?:watch\?v=|shorts/)|youtu\.be/)([\w-]{11})(?:[?&].*)?',line.strip(),re.ASCII)
        if m:ids.append(m[1])
    return list(dict.fromkeys(ids))

class Button:
    def __init__(self,path):
        self.path=path
        self.count=0
        self.last=None
    def click(self):
        self.count+=1
        if self.count<30:return
        self.count=0
        pool=videos(self.path)
        if pool:
            self.last=random.choice([v for v in pool if v!=self.last] or pool)
            webbrowser.open('https://www.youtube.com/watch?v='+self.last)
