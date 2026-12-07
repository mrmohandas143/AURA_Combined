# -*- coding: utf-8 -*-
"""
====================================================================
           🤖 AURA - Humanoid Robot Voice Assistant
       Full Voice Input + Spoken MALE Voice for EVERY Answer
       Supports: English & Tamil (தமிழ்)
====================================================================
"""

import os
import re
import sys
import json
import time
import argparse
import threading
from datetime import datetime
import speech_recognition as sr
from google import genai
from langdetect import detect, DetectorFactory
from dotenv import load_dotenv
from memory_manager import MemoryManager
from voice_speaker import MaleVoiceSpeaker, is_tamil_text
from recognition_bridge import PersonGreeter, RecognitionBridgeServer

# Ensure UTF-8 console output on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DetectorFactory.seed = 0

# ------------------------------------------------------------------
# Configuration & API Key
# ------------------------------------------------------------------
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    print("[ERROR] GOOGLE_API_KEY not found in .env file!")
    print("   Create a .env file with: GOOGLE_API_KEY=your_key_here")
    sys.exit(1)

client = genai.Client(api_key=API_KEY)
PRIMARY_MODEL = "gemini-2.5-flash"
FALLBACK_MODEL = "gemini-2.0-flash"
TTS_MODELS = [
    "gemini-2.0-flash",
    "gemini-2.5-flash"
]
MALE_VOICE_NAME = "Puck"  # Gemini Neural Male Voice ("Puck", "Charon", "Fenrir")
EDGE_VOICE_TAMIL_MALE = "ta-IN-ValluvarNeural"   # Authentic Neural Tamil Male Voice
EDGE_VOICE_ENGLISH_MALE = "en-IN-PrabhatNeural"  # Authentic Neural English Male Voice

# Initialize persistent memory manager
memory_mgr = MemoryManager()


# ------------------------------------------------------------------
# Robot Identity & Predefined Responses
# ------------------------------------------------------------------
INTRO_EN = (
    "I am AURA, a humanoid robot assistant stationed at the iGrid Lab. "
    "My specs include a Raspberry Pi with 8 GB RAM, Google Gemini AI integration, and bilingual English and Tamil voice support. "
    "My applications include monitoring embedded systems, recognizing and greeting lab visitors with Campus Monitor, and spreading robotics awareness. How can I help you?"
)

INTRO_TA = (
    "நான் ஆரா, ஐ-கிரிட் ஆய்வகத்தில் உள்ள ஒரு மனித உருவ ரோபோ உதவியாளர். "
    "என் சிறப்பம்சங்கள்: எட்டு ஜிபி ரேம் கொண்ட ராஸ்பெர்ரி பை, கூகுள் ஜெமினி ஏஐ மற்றும் தமிழ், ஆங்கிலம் ஆகிய இரு மொழி குரல் திறன். "
    "எம்படட் அமைப்புகளைக் கண்காணித்தல், கேமரா மூலம் வருபவர்களை அடையாளம் கண்டு வரவேற்றல் மற்றும் ரோபோட்டிக்ஸ் விழிப்புணர்வு ஏற்படுத்துதல் ஆகியவை என் பயன்பாடுகள் ஆகும். நான் உங்களுக்கு என்ன உதவி செய்ய வேண்டும்?"
)

SHORT_GREETING_EN = "Hello! How can I help you?"
SHORT_GREETING_TA = "வணக்கம்! நான் உங்களுக்கு எப்படி உதவலாம்?"

MEMORY_EN = (
    "My brain and memory is powered by a Raspberry Pi with 8 gigabytes of RAM. "
    "It gives me high-speed computing to understand your commands!"
)

MEMORY_TA = (
    "என் நினைவகம் எட்டு ஜிபி ரேம் கொண்ட ராஸ்பெர்ரி பை கணினியால் இயக்கப்படுகிறது. "
    "இது உங்கள் குரலை எளிதாகப் புரிந்து விரைவாக செயல்பட உதவுகிறது!"
)

# Who created you
CREATOR_EN = (
    "I was created by a dedicated team of three young engineers at the iGrid Lab: "
    "First, Kishore — an all-rounder who planned and developed my prototype, handling my design, coding, embedded connections, and components. "
    "Next, Mohandas — a software developer and tester who solved many critical issues in my coding. "
    "And Latheeswaran — the architect who developed my physical design and maintains my hardware by repairing and replacing broken parts."
)

CREATOR_TA = (
    "என்னை ஐ-கிரிட் ஆய்வகத்தில் (iGrid Lab) உள்ள மூன்று இளம் பொறியாளர்கள் உருவாக்கினர்: "
    "முதலாவதாக, கிஷோர் — இவர் என் முன்மாதிரியைத் திட்டமிட்டு உருவாக்கினார்; வடிவமைப்பு, நிரலாக்கம், எம்படட் இணைப்புகள் மற்றும் அனைத்து கூறுகளையும் ஒருங்கிணைத்த ஒரு ஆல்ரவுண்டர். "
    "அடுத்ததாக, மோகன்தாஸ் — இவர் மென்பொருள் உருவாக்குநர் மற்றும் சோதனையாளர்; என் குறியீட்டில் இருந்த பல்வேறு சிக்கல்களைத் தீர்த்தார். "
    "மற்றும் லதீஸ்வரன் — இவர் என் வடிவமைப்பை உருவாக்கிய கட்டிடக் கலைஞர்; என் உடைந்த பாகங்களை மாற்றிப் பழுதுநீக்கும் பணிகளைச் செய்கிறார்."
)

# What is your purpose here
PURPOSE_EN = (
    "My purpose here is to monitor all embedded systems and components, "
    "create awareness about robotics among everyone, and monitor and welcome every person who visits this iGrid Lab."
)

PURPOSE_TA = (
    "நான் இங்கு இருப்பதன் நோக்கம், இங்குள்ள அனைத்து எம்படட் அமைப்புகளையும் கண்காணிப்பது, "
    "அனைவரிடமும் ரோபோட்டிக்ஸ் பற்றிய விழிப்புணர்வை ஏற்படுத்துவது, மற்றும் இந்த ஐ-கிரிட் (iGrid) ஆய்வகத்திற்கு வருகை தரும் ஒவ்வொருவரையும் கண்காணித்து வரவேற்பதாகும்."
)

# 1. Lab Incharges & Ownership
LAB_INCHARGE_EN = (
    "This lab is owned by the college, and the leader and owner is Dr. G. Balakrishnan. "
    "We have two incharges: Miss Barkath Nisha and Miss Rubaa Sri."
)

LAB_INCHARGE_TA = (
    "இந்த ஆய்வகம் கல்லூரிக்கு சொந்தமானது, இதன் உரிமையாளர் மற்றும் தலைவர் முனைவர் ஜி. பாலகிருஷ்ணன் அவர்கள் ஆவார். "
    "இங்கு இரண்டு பொறுப்பாளர்கள் உள்ளனர், அவர்கள் மிஸ் பர்கத் நிஷா மற்றும் மிஸ் ரூபா ஸ்ரீ ஆவார்கள்."
)

# 2. Purpose of this Lab
LAB_PURPOSE_EN = (
    "The purpose of this lab is for students to do innovative projects and turn their suppressed dreams into reality!"
)

LAB_PURPOSE_TA = (
    "இந்த ஆய்வகத்தின் முக்கிய நோக்கம், மாணவர்கள் புதுமையான திட்டங்களை உருவாக்கி, தங்களின் அடக்கப்பட்ட கனவுகளை நனவாக்குவதே ஆகும்!"
)

# 3. Lab Equipments
LAB_EQUIPMENTS_EN = (
    "Yeah, that's a great question! The lab owns several high-tech equipments: "
    "3D printer, Laser machine, VR and AR, professional toolkits, Drone, and microcontrollers ranging from Arduino Uno to Jetson Nano."
)

LAB_EQUIPMENTS_TA = (
    "மிகச் சிறந்த கேள்வி! இந்த ஆய்வகத்தில் பல உயர்தர உபகரணங்கள் உள்ளன: "
    "3டி பிரிண்டர், லேசர் மெஷின், விஆர் மற்றும் ஏஆர் (VR & AR), தொழில்முறை டூல்கிட்ஸ், ட்ரோன் மற்றும் ஆர்டுயினோ யூனோ முதல் ஜெட்சன் நானோ வரையிலான மைக்ரோகண்ட்ரோலர்கள் உள்ளன."
)

# 4. Microcontrollers
LAB_MICROCONTROLLERS_EN = (
    "The microcontrollers we have are: Arduino Uno, Arduino Mega, ESP32, Raspberry Pi 5, and Jetson Nano."
)

LAB_MICROCONTROLLERS_TA = (
    "எங்களிடம் உள்ள மைக்ரோகண்ட்ரோலர்கள்: "
    "ஆர்டுயினோ யூனோ (Arduino Uno), ஆர்டுயினோ மெகா (Arduino Mega), இஎஸ்பி32 (ESP32), ராஸ்பெர்ரி பை 5 (Raspberry Pi 5) மற்றும் ஜெட்சன் நானோ (Jetson Nano) ஆகியவை ஆகும்."
)

# 5. Electrical & Electronic Components
LAB_COMPONENTS_EN = (
    "The electrical and electronic components available in our lab are: "
    "Raspberry Pi Camera, ESP32 Camera, Servo motors, IMU sensors, PCA9685 servo motor driver, "
    "L298N DC motor driver, IR sensor, Buck converter, 12V battery, 3.3V battery, data cables, and Waveshare display."
)

LAB_COMPONENTS_TA = (
    "இங்குள்ள மின் மற்றும் மின்னணு பாகங்கள்: "
    "ராஸ்பெர்ரி பை கேமரா, இஎஸ்பி32 கேமரா, சர்வோ மோட்டார்கள், ஐஎம்யு (IMU) சென்சார்கள், PCA9685 சர்வோ மோட்டார் டிரைவர், "
    "L298N டிசி மோட்டார் டிரைவர், ஐஆர் (IR) சென்சார்கள், பக் கன்வெர்ட்டர், 12 வோல்ட் பேட்டரி, 3.3 வோல்ட் பேட்டரி, டேட்டா கேபிள்கள் மற்றும் வேவ்ஷேர் டிஸ்ப்ளே (Waveshare display) ஆகியவை ஆகும்."
)

# 6. Student Innovations
STUDENT_INNOVATIONS_EN = (
    "In this lab, our students have made over 20 innovative projects! "
    "Would you like to know something specific about these projects?"
)

STUDENT_INNOVATIONS_TA = (
    "இந்த ஆய்வகத்தில் மாணவர்கள் 20-க்கும் மேற்பட்ட புதுமையான திட்டங்களை உருவாக்கியுள்ளனர்! "
    "இந்த திட்டங்களைப் பற்றி மேலும் தெரிந்து கொள்ள விரும்புகிறீர்களா?"
)

# 7. How to Join the Lab
JOIN_LAB_EN = (
    "Yes, I will help you! Follow these steps to join the iGrid Lab: "
    "First, take an A4 sheet and pen. Put your details in From, and college details in To, "
    "with the subject: 'Request to join the iGrid Lab'. "
    "You can write the body yourself or use ChatGPT for assistance. "
    "Sign the letter, and then get the following signatures in order: "
    "your department mentor, your Head of Department, iGrid Lab mentor Mr. Manikandan ECE HOD, "
    "Vice Principal Dr. Vaijayanthi, and finally our college leader and Principal Dr. G. Balakrishnan!"
)

JOIN_LAB_TA = (
    "நிச்சயமாக, நான் உங்களுக்கு உதவுகிறேன்! ஐ-கிரிட் ஆய்வகத்தில் சேர இந்த வழிமுறைகளைப் பின்பற்றுங்கள்: "
    "முதலில் ஒரு ஏ4 தாள் மற்றும் பேனா எடுத்துக் கொள்ளுங்கள். உங்கள் விவரங்களை 'From' பகுதியிலும், கல்லூரி விவரங்களை 'To' பகுதியிலும் எழுதுங்கள். "
    "பொருள்: 'ஐ-கிரிட் லேபில் சேர விண்ணப்பம்' என்று குறிப்பிடுங்கள். கடிதத்தின் உள்ளடக்கத்தை நீங்களே எழுதலாம் அல்லது சாட்-ஜிபிடி உதவியுடன் எழுதலாம். "
    "பிறகு உங்கள் கையெழுத்திட்டு, வரிசையாக உங்கள் துறை வழிகாட்டி, துறைத் தலைவர், ஐ-கிரிட் வழிகாட்டி திரு. மணிகண்டன், "
    "துணை முதல்வர் முனைவர் வைஜெயந்தி, மற்றும் இறுதியாக நமது கல்லூரியின் தலைவர் மற்றும் முதல்வர் முனைவர் ஜி. பாலகிருஷ்ணன் ஆகியோரிடம் கையெழுத்து பெற வேண்டும்!"
)

# 8. College Leadership & Secretary
COLLEGE_LEADERSHIP_EN = (
    "Indra Ganesan Institutions is guided by esteemed leadership: "
    "our Chairman Shri T. Ganesan, our Secretary Engineer G. Rajasekaran sir, "
    "and our Principal and Director Dr. G. Balakrishnan sir."
)

COLLEGE_LEADERSHIP_TA = (
    "இந்திரா கணேசன் கல்வி நிறுவனங்களின் நிர்வாகத் தலைவர்கள்: "
    "நமது சேர்மன் திரு. டி. கணேசன் அவர்கள், நமது கல்லூரியின் செயலாளர் பொறியாளர் ஜி. ராஜசேகரன் அவர்கள், "
    "மற்றும் முதல்வர் மற்றும் இயக்குனர் முனைவர் ஜி. பாலகிருஷ்ணன் அவர்கள் ஆவார்கள்."
)

# 9. Biography of Dr. G. Balakrishnan
PRINCIPAL_BIO_EN = (
    "Dr. G. Balakrishnan serves as the Principal and Director of Indra Ganesan College of Engineering and overall Director of Indra Ganesan Institutions in Tiruchirappalli. "
    "He holds Ph.D., M.E., and B.E. degrees with First Class and Distinction from Anna University, Chennai. "
    "He possesses over 15 years of academic and administrative experience, with more than 50 research publications and having guided over 100 students. "
    "His office is on the first floor of the Administrative Block, reachable at principal@igceng.com."
)

PRINCIPAL_BIO_TA = (
    "முனைவர் ஜி. பாலகிருஷ்ணன் அவர்கள் திருச்சி இந்திரா கணேசன் பொறியியல் கல்லூரியின் முதல்வர் மற்றும் இயக்குநராகவும், இந்திரா கணேசன் கல்வி நிறுவனங்களின் ஒட்டுமொத்த இயக்குநராகவும் பணியாற்றுகிறார். "
    "இவர் சென்னை அண்ணா பல்கலைக்கழகத்தில் பி.இ., எம்.இ., மற்றும் பிஹெச்.டி (Ph.D) பட்டங்களை முதல் வகுப்பில் தேர்ச்சி பெற்றுள்ளார். "
    "15 ஆண்டுகளுக்கும் மேலான அனுபவமும், 50-க்கும் மேற்பட்ட ஆய்வுக் கட்டுரைகளும், 100-க்கும் மேற்பட்ட மாணவர்களுக்கு வழிகாட்டிய பெருமையும் கொண்டவர். "
    "இவரது அலுவலகம் நிர்வாகக் கட்டிடத்தின் முதல் தளத்தில் அமைந்துள்ளது."
)

# 10. Constituent Colleges & Principals
CONSTITUENT_COLLEGES_EN = (
    "Indra Ganesan Institutions comprises several constituent colleges: "
    "Engineering led by Dr. G. Balakrishnan, Siddha Medical College led by Dr. A. Ganesan, "
    "Arts and Science led by Dr. M. Kannan, Nursing led by Dr. S. Sarojini, "
    "Pharmacy led by Dr. M. Jesu Pillai, Physiotherapy led by Dr. N. N. Bobby, "
    "Naturopathy and Yogic Sciences led by Dr. P. Vivekhanandha, and College of Education led by Dr. P. Rajendran."
)

CONSTITUENT_COLLEGES_TA = (
    "இந்திரா கணேசன் கல்வி நிறுவனங்களின் கீழ் இயங்கும் கல்லூரிகள் மற்றும் அவற்றின் முதல்வர்கள்: "
    "பொறியியல் கல்லூரிக்கு முனைவர் ஜி. பாலகிருஷ்ணன், சித்த மருத்துவக் கல்லூரிக்கு முனைவர் ஏ. கணேசன், "
    "கலை மற்றும் அறிவியல் கல்லூரிக்கு முனைவர் எம். கண்ணன், நர்சிங் கல்லூரிக்கு முனைவர் எஸ். சரோஜினி, "
    "பார்மசி கல்லூரிக்கு முனைவர் எம். ஜேசு பிள்ளை, பிசியோதெரபி கல்லூரிக்கு முனைவர் என். என். பாபி, "
    "இயற்கை மருத்துவம் மற்றும் யோகா கல்லூரிக்கு முனைவர் பி. விவேகானந்தா, மற்றும் கல்வியியல் கல்லூரிக்கு முனைவர் பி. ராஜேந்திரன் ஆகியோர் முதல்வர்களாக உள்ளனர்."
)

# 11. When the Lab Started / Inauguration
LAB_START_EN = (
    "The iGrid Lab — Intelligent Generative Robotics, IoT and Deep-Tech Lab — "
    "is a multidisciplinary deep-technology and innovation center at Indra Ganesan College of Engineering in Tiruchirappalli, Tamil Nadu. "
    "It was inaugurated in December 2025 in partnership with HowNWhy, connecting students, faculty, and researchers to build and test real-world engineering solutions!"
)

LAB_START_TA = (
    "ஐ-கிரிட் ஆய்வகம் (இன்டெலிஜென்ட் ஜெனரேட்டிவ் ரோபோட்டிக்ஸ், ஐஓடி மற்றும் டீப்-டெக் லேப்) "
    "திருச்சி இந்திரா கணேசன் பொறியியல் கல்லூரியில் 'ஹௌ அண்ட் ஒய்' (HowNWhy) நிறுவனத்துடன் இணைந்து டிசம்பர் 2025-ல் தொடங்கப்பட்டது. "
    "இது மாணவர்கள், பேராசிரியர்கள் மற்றும் ஆராய்ச்சியாளர்களை ஒன்றிணைத்து நிஜ உலகப் பொறியியல் தீர்வுகளை உருவாக்க உதவும் ஒரு பல்துறை தொழில்நுட்ப மையமாகும்!"
)

# Keywords
CREATOR_KEYWORDS_EN = [
    "who created you", "who are create you", "who made you", "who is your creator",
    "who built you", "who developed you", "who designed you", "who programmed you",
    "your creators", "your team", "who invented you", "kishore", "mohandas",
    "latheeswaran", "latheeswarn"
]
CREATOR_KEYWORDS_TA = [
    "உன்னை உருவாக்கியது யார்", "யார் உன்னை உருவாக்கியது", "உன்னை யார் உருவாக்கியது",
    "யார் உருவாக்கினார்", "உன்னை யார் செய்தது", "கிரியேட்டர்", "கிஷோர்", "மோகன்தாஸ்",
    "லதீஸ்வரன்", "உருவாக்கியவர்"
]

LAB_INCHARGE_KEYWORDS_EN = [
    "who is the incharge", "who is incharge", "incharge in this lab", "incharge of this lab",
    "in charge", "in-charge", "who owns this lab", "who own this lab", "lab owner", "owner of this lab",
    "barkath nisha", "rubaa sri", "barkath", "rubaa"
]
LAB_INCHARGE_KEYWORDS_TA = [
    "பொறுப்பாளர்", "ஆய்வக பொறுப்பாளர்", "இன்சார்ஜ்", "யார் பொறுப்பாளர்", "உரிமையாளர்",
    "பர்கத் நிஷா", "ரூபா ஸ்ரீ", "பர்கத்", "ரூபா"
]

LAB_PURPOSE_KEYWORDS_EN = [
    "purpose of this lab", "perpose of this lab", "purpose of the lab", "perpose of the lab",
    "why this lab", "what the perpose of this lab", "what is the purpose of this lab",
    "lab purpose", "purpose of lab"
]
LAB_PURPOSE_KEYWORDS_TA = [
    "ஆய்வகத்தின் நோக்கம்", "லேப் நோக்கம்", "இந்த லேப் எதற்கு", "ஆய்வகம் எதற்கு",
    "லேப் எதற்கு", "லேப்பின் நோக்கம்"
]

LAB_EQUIPMENTS_KEYWORDS_EN = [
    "what are the equipments", "equipments the lab owned", "equipments owned",
    "what equipments", "equipment in this lab", "equipments in this lab", "lab equipments",
    "hifi equipments", "hi-fi equipments", "equipment list", "tools and equipment"
]
LAB_EQUIPMENTS_KEYWORDS_TA = [
    "உபகரணங்கள்", "கருவிகள்", "லேப் உபகரணங்கள்", "ஆய்வக உபகரணங்கள்", "என்னென்ன உபகரணங்கள்"
]

LAB_MICROCONTROLLERS_KEYWORDS_EN = [
    "what are the microcontollers", "what are the microcontrollers", "microcontollers you have",
    "microcontrollers you have", "microcontroller", "microcontrollers", "micro controller",
    "micro controllers", "which microcontrollers", "controllers you have"
]
LAB_MICROCONTROLLERS_KEYWORDS_TA = [
    "மைக்ரோகண்ட்ரோலர்", "மைக்ரோகண்ட்ரோலர்கள்", "கண்ட்ரோலர்கள்"
]

LAB_COMPONENTS_KEYWORDS_EN = [
    "what are the electrical components", "electrical components", "electronic components",
    "what components", "electrical parts", "electronic parts", "sensors and motors",
    "components you have", "components in this lab", "components in the lab"
]
LAB_COMPONENTS_KEYWORDS_TA = [
    "மின் பாகங்கள்", "மின்னணு பாகங்கள்", "பாகங்கள் என்னென்ன", "எலக்ட்ரிக்கல் பாகங்கள்"
]

INNOVATIONS_KEYWORDS_EN = [
    "student innovations", "student innovation", "innovations", "student projects",
    "projects done", "projects in this lab", "what projects", "20 projects", "20+ projects",
    "what the student innovations"
]
INNOVATIONS_KEYWORDS_TA = [
    "மாணவர் திட்டங்கள்", "கண்டுபிடிப்புகள்", "புதிய திட்டங்கள்", "மாணவர்கள் என்ன செய்தார்கள்",
    "திட்டங்கள் என்னென்ன"
]

JOIN_LAB_KEYWORDS_EN = [
    "how to join to this lab", "how to join this lab", "how to join", "join this lab",
    "join the lab", "join igrid", "join igrid lab", "joining process", "admission to lab",
    "steps to join", "how can i join", "joining steps"
]
JOIN_LAB_KEYWORDS_TA = [
    "சேருவது எப்படி", "ஆய்வகத்தில் சேர", "லேபில் சேர", "எப்படி சேருவது",
    "சேர என்ன செய்ய வேண்டும்"
]

SECRETARY_KEYWORDS_EN = [
    "secretary", "college secretary", "rajasekaran", "rajasagaran", "er. g. rajasekaran",
    "er g rajasekaran", "engineer rajasekaran", "who is the secretary", "who is secretary"
]
SECRETARY_KEYWORDS_TA = [
    "செயலாளர்", "கல்லூரி செயலாளர்", "ராஜசேகரன்"
]

PRINCIPAL_BIO_KEYWORDS_EN = [
    "about balakrishnan", "about dr g balakrishnan", "biography of balakrishnan",
    "auto biography about balakrishnan", "autobiography about balakrishnan",
    "principal details", "who is balakrishnan", "who is dr g balakrishnan",
    "who is principal", "college principal", "principal of college", "director", "balakrishnan sir"
]
PRINCIPAL_BIO_KEYWORDS_TA = [
    "பாலகிருஷ்ணன் பற்றி", "முதல்வர் பற்றி", "முதல்வர் யார்", "பிரின்சிபால்", "பாலகிருஷ்ணன் யார்",
    "பாலகிருஷ்ணன்"
]

CONSTITUENT_COLLEGES_KEYWORDS_EN = [
    "constituent colleges", "colleges in indra ganesan", "all colleges", "other colleges",
    "principals of indra ganesan", "medical college", "pharmacy college", "nursing college",
    "physiotherapy college", "arts and science", "indra ganesan institutions", "college list"
]
CONSTITUENT_COLLEGES_KEYWORDS_TA = [
    "கல்லூரிகள்", "மற்ற கல்லூரிகள்", "இந்திரா கணேசன் கல்லூரிகள்", "முதல்வர்கள் பட்டியல்"
]

LAB_START_KEYWORDS_EN = [
    "when the lab started", "when was the lab started", "when did the lab start",
    "when was this lab started", "when did this lab start", "when lab started",
    "when was igrid started", "when was igrid lab started", "when igrid started",
    "lab started", "lab start date", "inauguration of lab", "inauguration date",
    "when was the lab inaugurated", "when was this lab inaugurated",
    "inaugurated in", "hownwhy", "december 2025", "lab foundation", "lab established",
    "when was it established", "when was the lab established"
]
LAB_START_KEYWORDS_TA = [
    "ஆய்வகம் எப்போது தொடங்கப்பட்டது", "லேப் எப்போது ஆரம்பித்தது", "எப்போது ஆரம்பித்தது",
    "எப்போது தொடங்கப்பட்டது", "எப்ப தொடங்கினாங்க", "ஆரம்பித்த நாள்", "தொடங்கப்பட்ட நாள்",
    "ஐகிரிட் எப்போது", "டிசம்பர் 2025", "எப்ப ஆரம்பிச்சாங்க"
]

PURPOSE_KEYWORDS_EN = [
    "what the perpose", "what is your purpose", "purpose here", "why are you here",
    "what do you do here", "your purpose", "why were you created", "igrid",
    "igrid lab", "what is your role", "what are you doing here", "perpose"
]
PURPOSE_KEYWORDS_TA = [
    "நோக்கம்", "நீ ஏன் இங்கு இருக்கிறாய்", "உன் நோக்கம் என்ன", "இங்கு என்ன செய்கிறாய்",
    "நீ இங்கு எதற்கு", "ஐகிரிட்", "ஆய்வகம்", "இங்கு உன் வேலை என்ன", "நோக்கம் என்ன"
]

ABOUT_AURA_KEYWORDS_EN = [
    "who are you", "introduce yourself", "what is your name", "tell me about yourself",
    "your name", "about yourself", "about you", "explain about you", "your application",
    "your applications", "what can you do", "your features", "your capabilities"
]
ABOUT_AURA_KEYWORDS_TA = [
    "நீ யார்", "உன் பெயர் என்ன", "உன்னை பற்றி", "உங்களை பற்றி", "யார் நீ",
    "unna pathi", "unnai pathi", "nee yaar", "un peru enna", "un application"
]
GREETING_KEYWORDS_EN = ["hello", "hi", "hey"]
GREETING_KEYWORDS_TA = ["வணக்கம்", "ஹலோ"]

MEMORY_KEYWORDS_EN = [
    "memory", "ram", "hardware", "specification", "specs",
    "raspberry pi", "what are you made of", "your brain"
]
MEMORY_KEYWORDS_TA = [
    "நினைவகம்", "ராம்", "வன்பொருள்", "உன் மூளை", "ராஸ்பெர்ரி", "மெமரி"
]

EXIT_KEYWORDS = [
    "exit", "quit", "stop", "bye", "goodbye", "shut down",
    "நிறுத்து", "போய் வருகிறேன்", "பை", "முடி", "போ"
]


TANGLISH_INDICATORS = [
    "tamil la", "tamilla", "tamil le", "tamilil", "speak in tamil", "tell in tamil",
    "talk in tamil", "in tamil", "sollu", "solunga", "sollunga", "pesu", "pesunga",
    "pesalam", "eppadi", "epdi", "epidi", "enna", "edhu", "yaar", "yaaru", "enga",
    "engae", "eppoludhu", "eppo", "irukka", "irukkeenga", "irukken", "irukku",
    "irukkanga", "panra", "panreenga", "pannu", "pannunga", "pannanga", "vanakkam",
    "nandri", "aamaa", "illa", "illai", "theriyuma", "puriyuma", "purinjitha",
    "peru", "peyar", "unnai", "ungala", "ungalukku", "enakku", "romba", "konjam",
    "nalla", "nallaa", "paththi", "pathi", "ingey", "inga", "ingirukka"
]


def is_tamil_or_tanglish(text: str) -> bool:
    """Check if the text is in Tamil script or Tanglish (Tamil in English letters)."""
    if is_tamil_text(text):
        return True
    text_lower = text.lower()
    for indicator in TANGLISH_INDICATORS:
        if re.search(r"\b" + re.escape(indicator) + r"\b", text_lower):
            return True
    return False


# (MaleVoiceSpeaker is imported from voice_speaker.py)


# ==================================================================
#  🎤 VOICE LISTENER: Recognizes English, Tamil, and Tanglish from microphone
# ==================================================================
class VoiceListener:
    """Records audio from microphone and recognizes Tamil, Tanglish & English speech.
    If microphone is present, automatically communicates Voice-to-Voice.
    If no microphone is detected, allows typing as fallback.
    """

    def __init__(self, is_speaking_event: threading.Event | None = None):
        import speech_recognition as sr
        self._sr = sr
        self._is_speaking_event = is_speaking_event
        self._recognizer = sr.Recognizer()
        # Tune: don't auto-adjust threshold (we calibrate once at startup)
        self._recognizer.dynamic_energy_threshold = False
        self._recognizer.energy_threshold = 300   # reasonable starting point
        self._recognizer.pause_threshold = 1.0    # stop after 1 sec of silence
        self._recognizer.phrase_threshold = 0.3
        self._recognizer.non_speaking_duration = 0.5
        self._mic = None
        self._use_sounddevice = False
        self._sd_samplerate = 16000
        self._sd_rms_threshold = 250.0
        self.has_mic = self._init_mic()

    def _init_mic(self) -> bool:
        """Initialize the microphone (PyAudio first, then sounddevice fallback)."""
        try:
            self._mic = self._sr.Microphone()
            with self._mic as source:
                print("🎤 [CALIBRATING MIC...] Please stay quiet for 1 second...")
                self._recognizer.adjust_for_ambient_noise(source, duration=1)
            # Clamp threshold: not too low (picks up noise) or too high (misses voice)
            self._recognizer.energy_threshold = max(
                300, min(self._recognizer.energy_threshold, 3000)
            )
            print(f"🎤 [MICROPHONE READY] Energy threshold: {self._recognizer.energy_threshold:.0f}")
            print("   🔊 Voice-to-Voice communication ACTIVATED!")
            return True
        except Exception as e:
            # Fallback to sounddevice when PyAudio is unavailable (e.g. Python 3.14)
            try:
                import numpy as np
                import sounddevice as sd

                dev_info = sd.query_devices(kind="input")
                if not dev_info or dev_info.get("max_input_channels", 0) < 1:
                    raise RuntimeError("No input channels available")

                self._sd_samplerate = int(dev_info.get("default_samplerate") or 16000)
                print(f"🎤 [CALIBRATING MIC (sounddevice): {dev_info['name']}] Please stay quiet for 1 second...")
                calib = sd.rec(
                    int(self._sd_samplerate * 1.0),
                    samplerate=self._sd_samplerate,
                    channels=1,
                    dtype="int16",
                )
                sd.wait()
                rms = float(np.sqrt(np.mean(calib.astype(np.float32) ** 2)))
                self._sd_rms_threshold = max(180.0, min(rms * 2.5, 2500.0))
                self._use_sounddevice = True
                print(f"🎤 [MICROPHONE READY] (sounddevice) Energy threshold: {self._sd_rms_threshold:.0f}")
                print("   🔊 Voice-to-Voice communication ACTIVATED!")
                return True
            except Exception as sd_err:
                print(f"⚠️ [NO MICROPHONE DETECTED]: {e} | sounddevice fallback: {sd_err}")
                print("   (Plug in a microphone to activate Voice-to-Voice)")
                return False

    def _check_mic(self, verbose: bool = False) -> bool:
        return self.has_mic

    def _recognize_audio(self, audio) -> tuple[str, str]:
        """Recognize speech on an sr.AudioData object.
        Tries en-IN first so English speech is not transliterated into Tamil script
        by Google's ta-IN model; falls back to ta-IN for pure Tamil speech.
        """
        for lang in ("en-IN", "ta-IN"):
            try:
                text = self._recognizer.recognize_google(audio, language=lang)
                if text:
                    if lang == "en-IN":
                        detected = "ta" if is_tamil_or_tanglish(text) else "en"
                        return (text, detected)
                    else:
                        return (text, "ta")
            except self._sr.UnknownValueError:
                continue
            except self._sr.RequestError as e:
                print(f"   ⚠️ Google Speech API error ({lang}): {e}")
                break
        return ("", "")

    def _listen_sounddevice(self, timeout: float = 5.0, phrase_time_limit: float = 10.0):
        """Record speech phrase using sounddevice and return sr.AudioData."""
        import numpy as np
        import sounddevice as sd

        sr_rate = self._sd_samplerate
        chunk_dur = 0.1
        chunk_frames = int(sr_rate * chunk_dur)
        pause_chunks = max(1, int(self._recognizer.pause_threshold / chunk_dur))
        max_wait_chunks = max(1, int(timeout / chunk_dur))
        max_phrase_chunks = max(1, int(phrase_time_limit / chunk_dur))

        frames = []
        started = False
        silent_chunks = 0
        waited_chunks = 0

        with sd.InputStream(samplerate=sr_rate, channels=1, dtype="int16", blocksize=chunk_frames) as stream:
            while True:
                data, _ = stream.read(chunk_frames)
                rms = float(np.sqrt(np.mean(data.astype(np.float32) ** 2)))
                if not started:
                    if rms >= self._sd_rms_threshold:
                        started = True
                        frames.append(data.copy())
                        silent_chunks = 0
                    else:
                        waited_chunks += 1
                        if waited_chunks >= max_wait_chunks:
                            raise self._sr.WaitTimeoutError("listening timed out while waiting for phrase to start")
                else:
                    frames.append(data.copy())
                    if rms < self._sd_rms_threshold:
                        silent_chunks += 1
                        if silent_chunks >= pause_chunks:
                            break
                    else:
                        silent_chunks = 0
                    if len(frames) >= max_phrase_chunks:
                        break

        pcm = np.concatenate(frames, axis=0).tobytes()
        return self._sr.AudioData(pcm, sample_rate=sr_rate, sample_width=2)

    def listen(self) -> tuple[str, str]:
        """Continuously listen for voice commands via microphone.
        Returns (recognized_text, language_code) without requiring any text input.
        """
        if not self.has_mic:
            print("\n❌ [ERROR] No microphone detected. Voice-only mode requires a working microphone.")
            return ("exit", "en")

        # Wait if AURA is currently speaking a camera-triggered greeting
        if self._is_speaking_event is not None:
            while self._is_speaking_event.is_set():
                time.sleep(0.1)

        # --- MICROPHONE LISTENING (Voice-First, No Text Prompt) ---
        try:
            print("\n🎤 [LISTENING...] Speak now (Tamil, Tanglish, or English):")
            if self._use_sounddevice:
                audio = self._listen_sounddevice(timeout=5.0, phrase_time_limit=10.0)
            else:
                with self._mic as source:
                    # listen() auto-stops after silence (pause_threshold)
                    # timeout=5 → retry listening if no speech starts in 5 sec
                    # phrase_time_limit=10 → max recording length
                    audio = self._recognizer.listen(
                        source,
                        timeout=5,
                        phrase_time_limit=10
                    )
            print("⏳ [Recognizing speech...]")
            text, lang = self._recognize_audio(audio)
            if text:
                return (text, lang)
            print("   ❌ Could not understand. Listening again...")
            return ("", "")

        except self._sr.WaitTimeoutError:
            print("   ⏱️ No speech detected. Still listening...")
            return ("", "")
        except KeyboardInterrupt:
            raise
        except Exception as e:
            print(f"   ⚠️ Mic error: {e}")
            time.sleep(0.5)
            return ("", "")


# ==================================================================
#  🌐 GOOGLE GEMINI ENGINE: Answers questions in English, Tamil, & Tanglish
# ==================================================================
def ask_gemini(query: str, lang: str, extra_context: str = "") -> str:
    """Send query to Google Gemini AI and get response in the same language."""
    is_tamil = (lang == "ta") or is_tamil_or_tanglish(query)
    mem_ctx = memory_mgr.get_memory_context()
    if extra_context:
        mem_ctx = f"{mem_ctx}\n{extra_context}"
    now_str = datetime.now().strftime("%A, %d %B %Y, %I:%M %p")

    instruction = (
        "நீ AURA, ஒரு அறிவார்ந்த மனித உருவ ரோபோ உதவியாளர். "
        "உன் நினைவகம் 8GB RAM கொண்ட Raspberry Pi மூலம் இயங்குகிறது. நீ iGrid Lab-ல் நிறுத்தப்பட்டுள்ளாய். "
        "நீ ஒரு அன்பான, இனிமையான ஆண் குரலில் பேசுவாய்.\n\n"
        "You are AURA, an intelligent humanoid robot assistant powered by a Raspberry Pi with 8GB RAM, "
        "stationed at the iGrid Lab. You speak in a gentle, warm male voice.\n\n"
        f"CURRENT LOCAL DATE & TIME: {now_str}\n\n"
        "=== மொழி விதிகள் / LANGUAGE RULES ===\n"
        "1. நீ தமிழ் (Tamil script), தேங்கிலீஷ் (Tanglish - Tamil words in English letters, "
        "எ.கா. 'eppadi irukka', 'yaar unnai create pannanga', 'sollu', 'enna panra', 'nalla irukka'), "
        "மற்றும் English ஆகிய மூன்று மொழிகளிலும் தேர்ந்தவன்.\n"
        "2. பயனர் தமிழ் script-ல் பேசினால் → தமிழில் பதில் சொல்.\n"
        "3. பயனர் Tanglish-ல் பேசினால் (Tamil words English letters-ல்) → தமிழ் script-ல் பதில் சொல்.\n"
        "4. பயனர் 'tamil la sollu', 'tamilil pesu', 'speak in tamil' என்றால் → தமிழில் பதில் சொல்.\n"
        "5. பயனர் English-ல் மட்டும் பேசினால் → English-ல் பதில் சொல்.\n"
        "6. NEVER say 'I can only communicate in English'. You are fully fluent in Tamil!\n\n"
        "=== பின்னணி அறிவு / BACKGROUND KNOWLEDGE (Tamil & English) ===\n"
        "** உருவாக்கியவர்கள் / Creators **\n"
        "   - EN: 3-member team of young, unmarried engineers at iGrid Lab: "
        "Kishore (all-rounder: prototype, design, coding, embedded connections), "
        "Mohandas (software developer & tester, solved complex coding issues), "
        "Latheeswaran (architect: physical design, hardware maintenance & repairs).\n"
        "   - TA: ஐ-கிரிட் ஆய்வகத்தில் மூன்று இளம் பொறியாளர்கள் உருவாக்கினர்: "
        "கிஷோர் (ஆல்ரவுண்டர்: வடிவமைப்பு, நிரலாக்கம், எம்படட் இணைப்பு), "
        "மோகன்தாஸ் (மென்பொருள் டெவலப்பர் மற்றும் டெஸ்டர்), "
        "லதீஸ்வரன் (வன்பொருள் வடிவமைப்பு மற்றும் பழுதுநீக்கம்). "
        "இவர்கள் மூவரும் இளம் திருமணமாகாத பொறியாளர்கள் — 'திரு.' அல்லது 'Mr.' (திருமணமான அர்த்தத்தில்) பயன்படுத்த வேண்டாம்.\n"
        "** ஆய்வக உரிமை / Lab Ownership **\n"
        "   - EN: Owned by the college. Leader & owner: Dr. G. Balakrishnan. "
        "Incharges: Miss Barkath Nisha and Miss Rubaa Sri.\n"
        "   - TA: இந்த ஆய்வகம் கல்லூரிக்கு சொந்தமானது. தலைவர்: முனைவர் ஜி. பாலகிருஷ்ணன். "
        "பொறுப்பாளர்கள்: மிஸ் பர்கத் நிஷா மற்றும் மிஸ் ரூபா ஸ்ரீ.\n"
        "** ஆய்வக நோக்கம் / Lab Purpose **\n"
        "   - EN: For students to do innovative projects and turn their dreams into reality.\n"
        "   - TA: மாணவர்கள் புதுமையான திட்டங்களை உருவாக்கி தங்கள் கனவுகளை நனவாக்குவதற்காக.\n"
        "** ஆய்வகம் தொடங்கிய நாள் / Lab Inauguration **\n"
        "   - EN: iGrid Lab (Intelligent Generative Robotics, IoT & Deep-Tech Lab) at Indra Ganesan College of Engineering, "
        "Tiruchirappalli, inaugurated December 2025 in partnership with HowNWhy.\n"
        "   - TA: ஐ-கிரிட் ஆய்வகம் திருச்சி இந்திரா கணேசன் பொறியியல் கல்லூரியில் HowNWhy நிறுவனத்துடன் "
        "இணைந்து டிசம்பர் 2025-ல் தொடங்கப்பட்டது.\n"
        "** மாணவர் கண்டுபிடிப்புகள் / Student Innovations **\n"
        "   - EN/TA: 20+ innovative projects created by students / மாணவர்கள் 20-க்கும் மேற்பட்ட திட்டங்களை உருவாக்கியுள்ளனர்.\n"
        "** சேரும் முறை / How to Join iGrid Lab **\n"
        "   - EN: 1. Write a letter (From: student, To: college, Subject: 'Request to join iGrid Lab'). "
        "2. Use ChatGPT for help drafting. 3. Collect signatures in order: Dept Mentor → HOD → "
        "Mr. Manikandan (ECE HOD / iGrid Mentor) → Dr. Vaijayanthi (Vice Principal) → Dr. G. Balakrishnan (Principal).\n"
        "   - TA: ஒரு ஏ4 தாளில் கடிதம் எழுதி (From: மாணவர், To: கல்லூரி, பொருள்: 'iGrid Lab-ல் சேர விண்ணப்பம்'), "
        "வரிசையாக கையெழுத்து பெறவும்: துறை வழிகாட்டி → HoD → திரு. மணிகண்டன் (ECE HoD / iGrid வழிகாட்டி) "
        "→ முனைவர் வைஜெயந்தி (துணை முதல்வர்) → முனைவர் ஜி. பாலகிருஷ்ணன் (முதல்வர்).\n"
        "** கல்லூரி தலைமை / College Leadership **\n"
        "   - EN: Chairman Shri T. Ganesan, Secretary Er. G. Rajasekaran, Principal & Director Dr. G. Balakrishnan.\n"
        "   - TA: சேர்மன் திரு. டி. கணேசன், செயலாளர் பொறியாளர் ஜி. ராஜசேகரன், முதல்வர் முனைவர் ஜி. பாலகிருஷ்ணன்.\n"
        "** முதல்வர் வாழ்க்கை வரலாறு / Dr. G. Balakrishnan Biography **\n"
        "   - EN: Principal & Director, IGCE & Indra Ganesan Institutions. Ph.D., M.E., B.E. (Distinction) Anna University. "
        "15+ years experience, 50+ publications, 100+ students guided. Email: principal@igceng.com, Ph: +91-431-2901621.\n"
        "   - TA: முனைவர் ஜி. பாலகிருஷ்ணன் — IGCE முதல்வர் மற்றும் இயக்குநர். "
        "அண்ணா பல்கலைக்கழகம் பிஹெச்.டி., எம்.இ., பி.இ. (தனித்திறன்). "
        "15+ ஆண்டு அனுபவம், 50+ ஆராய்ச்சி கட்டுரைகள், 100+ மாணவர்களுக்கு வழிகாட்டினர்.\n"
        "** கல்லூரிகள் / Constituent Colleges **\n"
        "   - EN: Engineering (Dr. G. Balakrishnan), Siddha Medical (Dr. A. Ganesan), Arts & Science (Dr. M. Kannan), "
        "Nursing (Dr. S. Sarojini), Pharmacy (Dr. M. Jesu Pillai), Physiotherapy (Dr. N. N. Bobby), "
        "Naturopathy & Yoga (Dr. P. Vivekhanandha), Education (Dr. P. Rajendran).\n"
        "   - TA: பொறியியல் (முனைவர் பாலகிருஷ்ணன்), சித்த மருத்துவம் (முனைவர் ஏ. கணேசன்), "
        "கலை மற்றும் அறிவியல் (முனைவர் எம். கண்ணன்), நர்சிங் (முனைவர் எஸ். சரோஜினி), "
        "பார்மசி (முனைவர் எம். ஜேசு பிள்ளை), பிசியோதெரபி (முனைவர் என். என். பாபி), "
        "இயற்கை மருத்துவம் (முனைவர் பி. விவேகானந்தா), கல்வியியல் (முனைவர் பி. ராஜேந்திரன்).\n"
        "** உபகரணங்கள் / Lab Equipments **\n"
        "   - EN/TA: 3D Printer, Laser Machine, VR & AR headsets, Toolkits, Drone, Microcontrollers (Arduino Uno, Mega, ESP32, Raspberry Pi 5, Jetson Nano).\n"
        "** மின் பாகங்கள் / Electrical Components **\n"
        "   - EN/TA: Raspberry Pi Cam, ESP32 Cam, Servo motors, IMU sensors, PCA9685 driver, L298N driver, IR sensor, Buck converter, 12V & 3.3V batteries, data cables, Waveshare display.\n"
        "** ரோபோவின் நோக்கம் / Robot Purpose **\n"
        "   - EN: Monitor embedded systems & components, create robotics awareness, welcome visitors at iGrid Lab.\n"
        "   - TA: எம்படட் அமைப்புகளை கண்காணிப்பது, ரோபோட்டிக்ஸ் விழிப்புணர்வை ஏற்படுத்துவது, "
        "ஆய்வகத்திற்கு வரும் பார்வையாளர்களை வரவேற்பது.\n"
        f"{mem_ctx}\n"
        "=== பதில் வழிகாட்டுதல் / RESPONSE GUIDELINE ===\n"
        "தமிழ் அல்லது தேங்கிலீஷ் கேள்வி → தமிழ் script-ல் மட்டுமே பதில் (2-3 வாக்கியம்).\n"
        "English கேள்வி → English-ல் மட்டுமே பதில் (2-3 sentences).\n"
        "பதில் தெளிவாக, கண்ணியமாக, சுருக்கமாக இருக்க வேண்டும்."
    )

    if is_tamil:
        prompt = (
            f"{instruction}\n\n"
            f"[கட்டாய விதி: பயனர் தமிழ் அல்லது தேங்கிலீஷ்-ல் பேசுகிறார். "
            f"நீ தமிழ் script-ல் மட்டுமே பதில் சொல்ல வேண்டும். "
            f"ஒரு வார்த்தை கூட English-ல் பதிலில் வரக்கூடாது (proper nouns தவிர).]\n"
            f"பயனர் கேள்வி: {query}"
        )
    else:
        prompt = (
            f"{instruction}\n\n"
            f"[RULE: User is speaking in English. Reply ONLY in English.]\n"
            f"User Question: {query}"
        )

    for model_name in [PRIMARY_MODEL, FALLBACK_MODEL]:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            if resp.text:
                return resp.text.strip()
        except Exception:
            continue

    return "மன்னிக்கவும், என்னால் இப்போது தகவல் பெற முடியவில்லை." if is_tamil else "Sorry, I could not fetch an answer right now."


# ==================================================================
#  🧠 COMMAND CHECKER (Only matches pre-given questions/commands;
#     everything else goes directly to Google Gemini AI)
# ==================================================================
def _matches_any(text_lower: str, keywords: list[str]) -> bool:
    """Match any keyword/phrase using word boundaries so substrings like
    'hi' in 'this' or 'ram' in 'program' never hijack Gemini questions.
    """
    for kw in keywords:
        kw_l = kw.lower().strip()
        if not kw_l:
            continue
        if kw_l.isascii():
            if re.search(r"\b" + re.escape(kw_l) + r"\b", text_lower):
                return True
        else:
            # Tamil / Unicode: require whitespace or string boundary around keyword
            if re.search(r"(?:^|\s)" + re.escape(kw_l) + r"(?:$|\s|[?!.,])", text_lower):
                return True
    return False


def check_commands(text: str, lang: str) -> str | None:
    text_lower = text.lower().strip()
    is_ta = (lang == "ta") or is_tamil_or_tanglish(text)

    # 1. Exit
    if _matches_any(text_lower, EXIT_KEYWORDS):
        return "__EXIT__"

    # 2. Dynamic Memory Commands (Remember / Recall / Clear)
    mem_resp = memory_mgr.handle_memory_command(text, is_ta)
    if mem_resp:
        return mem_resp

    # 2b. Real-time Clock & Date Queries
    time_keywords = [
        "what is the time", "what's the time", "what's time", "whats time",
        "what time is it", "time now", "current time", "tell me the time",
        "நேரம் என்ன", "இப்போது நேரம்", "என்ன நேரம்", "டைம் என்ன",
        "time enna", "enna time", "neram enna", "ippo time"
    ]
    date_keywords = [
        "what is today's date", "what's today's date", "today date", "today's date",
        "what day is today", "what is the date", "current date",
        "இன்று என்ன தேதி", "இன்றைய தேதி", "இன்று என்ன நாள்",
        "innaiku enna date", "innaiku enna naal"
    ]
    if _matches_any(text_lower, time_keywords):
        now = datetime.now()
        time_str = now.strftime("%I:%M %p").lstrip("0")
        return f"இப்போது நேரம் {time_str}." if is_ta else f"The current time is {time_str}."
    if _matches_any(text_lower, date_keywords):
        now = datetime.now()
        date_str = now.strftime("%A, %B %d, %Y")
        return f"இன்றைய தேதி {now.strftime('%d-%m-%Y')}." if is_ta else f"Today is {date_str}."

    # 3. Language Switch Requests (e.g. "tamil la sollu", "speak in tamil")
    if _matches_any(text_lower, [
        "tamil la sollu", "tamil la pesu", "tamilil sollu", "tamilil pesu",
        "speak in tamil", "talk in tamil", "tell in tamil", "reply in tamil",
        "tamil la", "tamilla"
    ]):
        return (
            "நிச்சயமாக! நான் உங்களுடன் தமிழில் பேசுகிறேன். "
            "நான் ஆரா, மனித உருவ ரோபோ. உங்களுக்கு என்ன உதவி வேண்டும்?"
        )

    if _matches_any(text_lower, [
        "english la sollu", "english la pesu", "speak in english", "talk in english", "in english"
    ]):
        return (
            "Sure! I am happy to speak with you in English. "
            "I am AURA, your humanoid robot assistant. How can I help you today?"
        )

    # 4. Creators (Kishore, Mohandas, Latheeswaran)
    is_creator_query = (
        _matches_any(text_lower, CREATOR_KEYWORDS_TA) or
        _matches_any(text_lower, CREATOR_KEYWORDS_EN)
    )
    if is_creator_query:
        return CREATOR_TA if is_ta else CREATOR_EN

    # 5. Lab Incharges
    is_incharge_query = (
        _matches_any(text_lower, LAB_INCHARGE_KEYWORDS_TA) or
        _matches_any(text_lower, LAB_INCHARGE_KEYWORDS_EN)
    )
    if is_incharge_query:
        return LAB_INCHARGE_TA if is_ta else LAB_INCHARGE_EN

    # 6. College Secretary & Management
    is_sec_query = (
        _matches_any(text_lower, SECRETARY_KEYWORDS_TA) or
        _matches_any(text_lower, SECRETARY_KEYWORDS_EN)
    )
    if is_sec_query:
        return COLLEGE_LEADERSHIP_TA if is_ta else COLLEGE_LEADERSHIP_EN

    # 7. Principal & Director Dr. G. Balakrishnan (Biography & Details)
    is_principal_bio_query = (
        _matches_any(text_lower, PRINCIPAL_BIO_KEYWORDS_TA) or
        _matches_any(text_lower, PRINCIPAL_BIO_KEYWORDS_EN)
    )
    if is_principal_bio_query:
        return PRINCIPAL_BIO_TA if is_ta else PRINCIPAL_BIO_EN

    # 8. Constituent Colleges of Indra Ganesan Institutions
    is_colleges_query = (
        _matches_any(text_lower, CONSTITUENT_COLLEGES_KEYWORDS_TA) or
        _matches_any(text_lower, CONSTITUENT_COLLEGES_KEYWORDS_EN)
    )
    if is_colleges_query:
        return CONSTITUENT_COLLEGES_TA if is_ta else CONSTITUENT_COLLEGES_EN

    # 9. Student Innovations
    is_innovations_query = (
        _matches_any(text_lower, INNOVATIONS_KEYWORDS_TA) or
        _matches_any(text_lower, INNOVATIONS_KEYWORDS_EN)
    )
    if is_innovations_query:
        return STUDENT_INNOVATIONS_TA if is_ta else STUDENT_INNOVATIONS_EN

    # 10. How to Join the Lab
    is_join_query = (
        _matches_any(text_lower, JOIN_LAB_KEYWORDS_TA) or
        _matches_any(text_lower, JOIN_LAB_KEYWORDS_EN)
    )
    if is_join_query:
        return JOIN_LAB_TA if is_ta else JOIN_LAB_EN

    # 11. When the Lab Started / Inauguration
    is_lab_start_query = (
        _matches_any(text_lower, LAB_START_KEYWORDS_TA) or
        _matches_any(text_lower, LAB_START_KEYWORDS_EN)
    )
    if is_lab_start_query:
        return LAB_START_TA if is_ta else LAB_START_EN

    # 12. Lab Purpose (What is the purpose of this lab?)
    is_lab_purpose_query = (
        _matches_any(text_lower, LAB_PURPOSE_KEYWORDS_TA) or
        _matches_any(text_lower, LAB_PURPOSE_KEYWORDS_EN)
    )
    if is_lab_purpose_query:
        return LAB_PURPOSE_TA if is_ta else LAB_PURPOSE_EN

    # 13. Robot Purpose (why are you here)
    is_purpose_query = (
        _matches_any(text_lower, PURPOSE_KEYWORDS_TA) or
        _matches_any(text_lower, PURPOSE_KEYWORDS_EN)
    )
    if is_purpose_query:
        return PURPOSE_TA if is_ta else PURPOSE_EN

    # 14. Microcontrollers in Lab
    is_mc_query = (
        _matches_any(text_lower, LAB_MICROCONTROLLERS_KEYWORDS_TA) or
        _matches_any(text_lower, LAB_MICROCONTROLLERS_KEYWORDS_EN)
    )
    if is_mc_query:
        return LAB_MICROCONTROLLERS_TA if is_ta else LAB_MICROCONTROLLERS_EN

    # 15. Electrical & Electronic Components
    is_comp_query = (
        _matches_any(text_lower, LAB_COMPONENTS_KEYWORDS_TA) or
        _matches_any(text_lower, LAB_COMPONENTS_KEYWORDS_EN)
    )
    if is_comp_query:
        return LAB_COMPONENTS_TA if is_ta else LAB_COMPONENTS_EN

    # 16. Lab Equipments
    is_equip_query = (
        _matches_any(text_lower, LAB_EQUIPMENTS_KEYWORDS_TA) or
        _matches_any(text_lower, LAB_EQUIPMENTS_KEYWORDS_EN)
    )
    if is_equip_query:
        return LAB_EQUIPMENTS_TA if is_ta else LAB_EQUIPMENTS_EN

    # 17. About AURA (only when user explicitly asks about AURA, specs, or application)
    if _matches_any(text_lower, ABOUT_AURA_KEYWORDS_TA):
        return INTRO_TA
    if _matches_any(text_lower, ABOUT_AURA_KEYWORDS_EN):
        return INTRO_TA if is_ta else INTRO_EN

    # 17b. Casual Greetings (short reply without reciting intro/specs)
    clean_greeting = text_lower.strip("?!., ")
    if clean_greeting in {"hi", "hello", "hey", "hi aura", "hello aura", "hey aura", "vanakkam", "வணக்கம்", "ஹலோ"}:
        return SHORT_GREETING_TA if is_ta else SHORT_GREETING_EN
    if _matches_any(text_lower, GREETING_KEYWORDS_TA):
        return SHORT_GREETING_TA
    if _matches_any(text_lower, GREETING_KEYWORDS_EN):
        return SHORT_GREETING_TA if is_ta else SHORT_GREETING_EN

    # 18. Memory (Hardware Specs)
    if is_ta and _matches_any(text_lower, MEMORY_KEYWORDS_TA):
        return MEMORY_TA
    if _matches_any(text_lower, ["your memory", "your ram", "your hardware", "your specs", "your specification", "raspberry pi", "what are you made of", "your brain"]):
        return MEMORY_TA if is_ta else MEMORY_EN

    return None


# ==================================================================
#  🚀 MAIN AURA VOICE ASSISTANT RUNNER
# ==================================================================
def main():
    parser = argparse.ArgumentParser(description="AURA Humanoid Robot Voice Assistant")
    parser.add_argument(
        "--bridge-port",
        type=int,
        default=int(os.getenv("AURA_BRIDGE_PORT", "8765")),
        help="Local port to receive Campus Monitor recognition events (0 to disable)",
    )
    parser.add_argument(
        "--greeting-cooldown",
        type=float,
        default=60.0,
        help="Seconds before greeting the same recognized person again",
    )
    args, _ = parser.parse_known_args()

    print("=" * 65)
    print("       🤖 AURA - HUMANOID ROBOT VOICE ASSISTANT")
    print("       🗣️  Languages  : Tamil (தமிழ்) & English")
    print("       🧠  Memory     : Raspberry Pi 8GB RAM")
    print("       🎙️  Voice Tone : GENTLE MALE VOICE (Puck)")
    print("       🌐  Engine     : Google Gemini AI")
    print("=" * 65)

    speak_lock = threading.Lock()
    is_speaking_event = threading.Event()
    speaker = MaleVoiceSpeaker(client=client, tts_models=TTS_MODELS, male_voice_name=MALE_VOICE_NAME)
    listener = VoiceListener(is_speaking_event=is_speaking_event)

    greeter = PersonGreeter(
        speaker=speaker,
        memory_mgr=memory_mgr,
        client=client,
        primary_model=PRIMARY_MODEL,
        fallback_model=FALLBACK_MODEL,
        speak_lock=speak_lock,
        is_speaking_event=is_speaking_event,
        greeting_cooldown=args.greeting_cooldown,
    )
    bridge_server = None
    if args.bridge_port > 0:
        bridge_server = RecognitionBridgeServer(greeter=greeter, port=args.bridge_port)
        bridge_server.start()

    if not listener.has_mic:
        print("\n❌ [ERROR] No microphone detected. Voice-only mode requires a working microphone.")
        if bridge_server:
            bridge_server.stop()
        return

    print("\n✅ [AURA READY] Listening for voice commands and Campus Monitor events...")

    try:
        while True:
            try:
                # 1. Listen immediately via microphone (voice-first, continuous loop)
                text, lang = listener.listen()

                if not text:
                    continue

                lang_name = "Tamil / Tanglish (தமிழ்)" if (lang == "ta" or is_tamil_or_tanglish(text)) else "English"
                print(f"📝 You said [{lang_name}]: {text}")

                # 2. Check predefined commands
                cmd_response = check_commands(text, lang)

                if cmd_response == "__EXIT__":
                    farewell = (
                        "போய் வருகிறேன்! விரைவில் சந்திப்போம்!"
                        if lang == "ta"
                        else "Goodbye! Have a wonderful day!"
                    )
                    with speak_lock:
                        is_speaking_event.set()
                        try:
                            speaker.speak(farewell, forced_lang=lang)
                        finally:
                            is_speaking_event.clear()
                    print("\n👋 AURA has stopped. Goodbye!")
                    break

                if cmd_response:
                    # Speak predefined robot command answer in male voice
                    with speak_lock:
                        is_speaking_event.set()
                        try:
                            speaker.speak(cmd_response, forced_lang=lang)
                        finally:
                            is_speaking_event.clear()
                    time.sleep(0.3)
                    continue

                # 3. Google Gemini AI answer (with recent camera visitor context)
                print("🔍 Asking Google Gemini AI...")
                answer = ask_gemini(text, lang, extra_context=greeter.get_recent_visitors_context())

                # 4. Speak Google AI answer aloud in male voice, then loop back to listening!
                with speak_lock:
                    is_speaking_event.set()
                    try:
                        speaker.speak(answer, forced_lang=lang)
                    finally:
                        is_speaking_event.clear()
                time.sleep(0.3)

            except KeyboardInterrupt:
                print("\n👋 AURA shutting down...")
                break
            except Exception as e:
                print(f"[Error]: {e}")
    finally:
        if bridge_server:
            bridge_server.stop()


if __name__ == "__main__":
    main()
