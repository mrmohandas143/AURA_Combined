# -*- coding: utf-8 -*-
"""
====================================================================
           🤖 AURA - Text Mode (with MALE Voice Output)
       Type your questions, and AURA speaks aloud in a MALE voice!
       Supports: English & Tamil (தமிழ்)
====================================================================
"""

import os
import sys
import argparse
import threading
from google import genai
from dotenv import load_dotenv
from memory_manager import MemoryManager
from voice_speaker import MaleVoiceSpeaker, is_tamil_text
from recognition_bridge import PersonGreeter, RecognitionBridgeServer

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    print("[ERROR] GOOGLE_API_KEY not found in .env file!")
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
    "First, Kishore — he planned and developed my prototype as an all-rounder handling my design, coding, embedded connections, and components. "
    "Next, Mohandas — he is a software developer and tester who solved many critical issues in my coding. "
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

GREETING_KEYWORDS_EN = [
    "hello", "hi", "hey", "who are you", "introduce yourself",
    "what is your name", "tell me about yourself", "your name"
]
GREETING_KEYWORDS_TA = [
    "வணக்கம்", "ஹலோ", "நீ யார்", "உன் பெயர் என்ன", "உன்னை பற்றி", "ஆரா"
]

MEMORY_KEYWORDS_EN = [
    "memory", "ram", "hardware", "specification", "specs",
    "raspberry pi", "what are you made of", "your brain"
]
MEMORY_KEYWORDS_TA = [
    "நினைவகம்", "ராம்", "வன்பொருள்", "உன் மூளை", "ராஸ்பெர்ரி", "மெமரி"
]

EXIT_KEYWORDS = ["exit", "quit", "stop", "bye", "goodbye", "நிறுத்து", "போய் வருகிறேன்", "பை"]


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
    if is_tamil_text(text):
        return True
    text_lower = text.lower()
    for indicator in TANGLISH_INDICATORS:
        if indicator in text_lower:
            return True
    return False


# (MaleVoiceSpeaker is imported from voice_speaker.py)


def ask_gemini(query: str, is_tamil: bool) -> str:
    mem_ctx = memory_mgr.get_memory_context()
    instruction = (
        "நீ AURA, ஒரு அறிவார்ந்த மனித உருவ ரோபோ உதவியாளர். "
        "உன் நினைவகம் 8GB RAM கொண்ட Raspberry Pi மூலம் இயங்குகிறது. நீ iGrid Lab-ல் நிறுத்தப்பட்டுள்ளாய். "
        "நீ ஒரு அன்பான, இனிமையான ஆண் குரலில் பேசுவாய்.\n\n"
        "You are AURA, an intelligent humanoid robot assistant powered by a Raspberry Pi with 8GB RAM, "
        "stationed at the iGrid Lab. You speak in a gentle, warm male voice.\n\n"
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
        "இவர்கள் மூவரும் இளம் திருமணமாகாத பொறியாளர்கள்.\n"
        "** ஆய்வக உரிமை / Lab Ownership **\n"
        "   - EN: Owned by the college. Leader & owner: Dr. G. Balakrishnan. "
        "Incharges: Miss Barkath Nisha and Miss Rubaa Sri.\n"
        "   - TA: இந்த ஆய்வகம் கல்லூரிக்கு சொந்தமானது. தலைவர்: முனைவர் ஜி. பாலகிருஷ்ணன். "
        "பொறுப்பாளர்கள்: மிஸ் பர்கத் நிஷா மற்றும் மிஸ் ரூபா ஸ்ரீ.\n"
        "** ஆய்வக நோக்கம் / Lab Purpose **\n"
        "   - EN: For students to do innovative projects and turn their dreams into reality.\n"
        "   - TA: மாணவர்கள் புதுமையான திட்டங்களை உருவாக்கி தங்கள் கனவுகளை நனவாக்குவதற்காக.\n"
        "** ஆய்வகம் தொடங்கிய நாள் / Lab Inauguration **\n"
        "   - EN: iGrid Lab inaugurated December 2025 at Indra Ganesan College of Engineering, Tiruchirappalli, with HowNWhy.\n"
        "   - TA: ஐ-கிரிட் ஆய்வகம் திருச்சி இந்திரா கணேசன் பொறியியல் கல்லூரியில் HowNWhy-உடன் டிசம்பர் 2025-ல் தொடங்கப்பட்டது.\n"
        "** மாணவர் கண்டுபிடிப்புகள் / Student Innovations **\n"
        "   - EN/TA: 20+ innovative projects / மாணவர்கள் 20-க்கும் மேற்பட்ட திட்டங்களை உருவாக்கியுள்ளனர்.\n"
        "** சேரும் முறை / How to Join iGrid Lab **\n"
        "   - EN: Write letter (From: student, To: college, Subject: 'Request to join iGrid Lab'). "
        "Signatures in order: Dept Mentor → HOD → Mr. Manikandan (ECE HOD) → Dr. Vaijayanthi (VP) → Dr. G. Balakrishnan (Principal).\n"
        "   - TA: ஒரு ஏ4 தாளில் கடிதம் எழுதி, வரிசையாக கையெழுத்து பெறவும்: "
        "துறை வழிகாட்டி → HoD → திரு. மணிகண்டன் → முனைவர் வைஜெயந்தி → முனைவர் பாலகிருஷ்ணன்.\n"
        "** கல்லூரி தலைமை / College Leadership **\n"
        "   - EN: Chairman Shri T. Ganesan, Secretary Er. G. Rajasekaran, Principal & Director Dr. G. Balakrishnan.\n"
        "   - TA: சேர்மன் திரு. டி. கணேசன், செயலாளர் பொறியாளர் ஜி. ராஜசேகரன், முதல்வர் முனைவர் ஜி. பாலகிருஷ்ணன்.\n"
        "** முதல்வர் / Dr. G. Balakrishnan **\n"
        "   - EN: Principal & Director IGCE. Ph.D., M.E., B.E. (Distinction) Anna University. 15+ yrs, 50+ publications, 100+ students. Email: principal@igceng.com.\n"
        "   - TA: முனைவர் ஜி. பாலகிருஷ்ணன் — IGCE முதல்வர் மற்றும் இயக்குநர். "
        "அண்ணா பல்கலைக்கழகம் பிஹெச்.டி., எம்.இ., பி.இ. (தனித்திறன்). 15+ ஆண்டு அனுபவம்.\n"
        "** கல்லூரிகள் / Constituent Colleges **\n"
        "   - EN: Engineering (Dr. G. Balakrishnan), Siddha (Dr. A. Ganesan), Arts & Science (Dr. M. Kannan), "
        "Nursing (Dr. S. Sarojini), Pharmacy (Dr. M. Jesu Pillai), Physiotherapy (Dr. N. N. Bobby), "
        "Naturopathy (Dr. P. Vivekhanandha), Education (Dr. P. Rajendran).\n"
        "   - TA: பொறியியல் (முனைவர் பாலகிருஷ்ணன்), சித்த (முனைவர் கணேசன்), கலை அறிவியல் (முனைவர் கண்ணன்), "
        "நர்சிங் (முனைவர் சரோஜினி), பார்மசி (முனைவர் ஜேசு பிள்ளை), பிசியோ (முனைவர் பாபி), "
        "இயற்கை மருத்துவம் (முனைவர் விவேகானந்தா), கல்வியியல் (முனைவர் ராஜேந்திரன்).\n"
        "** உபகரணங்கள் / Equipments **\n"
        "   - EN/TA: 3D Printer, Laser Machine, VR & AR, Toolkits, Drone, Arduino Uno/Mega, ESP32, Raspberry Pi 5, Jetson Nano.\n"
        "** மின் பாகங்கள் / Components **\n"
        "   - EN/TA: Pi Cam, ESP32 Cam, Servo motors, IMU, PCA9685, L298N, IR sensor, Buck converter, batteries, Waveshare display.\n"
        "** ரோபோ நோக்கம் / Robot Purpose **\n"
        "   - EN: Monitor embedded systems, create robotics awareness, welcome visitors at iGrid Lab.\n"
        "   - TA: எம்படட் அமைப்புகளை கண்காணித்து, ரோபோட்டிக்ஸ் விழிப்புணர்வை ஏற்படுத்தி, பார்வையாளர்களை வரவேற்கிறேன்.\n"
        "=== பதில் வழிகாட்டுதல் / RESPONSE GUIDELINE ===\n"
        "தமிழ் அல்லது தேங்கிலீஷ் கேள்வி → தமிழ் script-ல் மட்டுமே பதில் (2-3 வாக்கியம்).\n"
        "English கேள்வி → English-ல் மட்டுமே பதில் (2-3 sentences).\n"
        "பதில் தெளிவாக, கண்ணியமாக, சுருக்கமாக இருக்க வேண்டும்.\n"
        f"{mem_ctx}"
    )

    if is_tamil or is_tamil_or_tanglish(query):
        prompt = f"{instruction}\n\n[USER INSTRUCTION: The user speaks Tamil/Tanglish. Respond ONLY in clear Tamil script (தமிழ்).]\nUser Question: {query}"
    else:
        prompt = f"{instruction}\n\nUser Question: {query}"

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

    return "மன்னிக்கவும், என்னால் இப்போது தகவல் பெற முடியவில்லை." if (is_tamil or is_tamil_or_tanglish(query)) else "Sorry, I could not fetch an answer right now."


def check_commands(text: str, is_tamil: bool) -> str | None:
    text_lower = text.lower()
    is_ta = is_tamil or is_tamil_or_tanglish(text)

    # 1. Exit
    if any(kw in text_lower for kw in EXIT_KEYWORDS):
        return "__EXIT__"

    # 2. Dynamic Memory Commands (Remember / Recall / Clear)
    mem_resp = memory_mgr.handle_memory_command(text, is_ta)
    if mem_resp:
        return mem_resp

    # 3. Language Switch Requests
    if any(kw in text_lower for kw in [
        "tamil la sollu", "tamil la pesu", "tamilil sollu", "tamilil pesu",
        "speak in tamil", "talk in tamil", "tell in tamil", "reply in tamil",
        "tamil la", "tamilla"
    ]):
        return (
            "நிச்சயமாக! நான் உங்களுடன் தமிழில் பேசுகிறேன். "
            "நான் ஆரா, மனித உருவ ரோபோ. உங்களுக்கு என்ன உதவி வேண்டும்?"
        )

    if any(kw in text_lower for kw in [
        "english la sollu", "english la pesu", "speak in english", "talk in english", "in english"
    ]):
        return (
            "Sure! I am happy to speak with you in English. "
            "I am AURA, your humanoid robot assistant. How can I help you today?"
        )

    # 4. Creators
    is_creator_query = (
        any(kw in text_lower for kw in CREATOR_KEYWORDS_TA) or
        any(kw in text_lower for kw in CREATOR_KEYWORDS_EN) or
        (("yaar" in text_lower or "who" in text_lower) and any(w in text_lower for w in ["create", "creator", "make", "made", "pann", "senj", "built"])) or
        any(w in text_lower for w in ["kishore", "mohandas", "latheeswaran", "latheeswarn"])
    )
    if is_creator_query:
        return CREATOR_TA if is_ta else CREATOR_EN

    # 5. Lab Incharges
    is_incharge_query = (
        any(kw in text_lower for kw in LAB_INCHARGE_KEYWORDS_TA) or
        any(kw in text_lower for kw in LAB_INCHARGE_KEYWORDS_EN) or
        "incharge" in text_lower or
        "in-charge" in text_lower or
        "in charge" in text_lower or
        "barkath" in text_lower or
        "rubaa" in text_lower or
        (("who" in text_lower or "yaar" in text_lower) and "incharge" in text_lower)
    )
    if is_incharge_query:
        return LAB_INCHARGE_TA if is_ta else LAB_INCHARGE_EN

    # 6. College Secretary & Management
    is_sec_query = (
        any(kw in text_lower for kw in SECRETARY_KEYWORDS_TA) or
        any(kw in text_lower for kw in SECRETARY_KEYWORDS_EN) or
        "rajasekaran" in text_lower or "rajasagaran" in text_lower or
        ("secretary" in text_lower and any(w in text_lower for w in ["college", "who", "sir"]))
    )
    if is_sec_query:
        return COLLEGE_LEADERSHIP_TA if is_ta else COLLEGE_LEADERSHIP_EN

    # 7. Principal & Director Dr. G. Balakrishnan (Biography & Details)
    is_principal_bio_query = (
        any(kw in text_lower for kw in PRINCIPAL_BIO_KEYWORDS_TA) or
        any(kw in text_lower for kw in PRINCIPAL_BIO_KEYWORDS_EN) or
        ("balakrishnan" in text_lower and any(w in text_lower for w in ["who", "about", "bio", "autobiography", "details", "sir", "dr"])) or
        ("principal" in text_lower and any(w in text_lower for w in ["who", "about", "details", "college", "director"]))
    )
    if is_principal_bio_query:
        return PRINCIPAL_BIO_TA if is_ta else PRINCIPAL_BIO_EN

    # 8. Constituent Colleges of Indra Ganesan Institutions
    is_colleges_query = (
        any(kw in text_lower for kw in CONSTITUENT_COLLEGES_KEYWORDS_TA) or
        any(kw in text_lower for kw in CONSTITUENT_COLLEGES_KEYWORDS_EN) or
        ("constituent" in text_lower and "college" in text_lower) or
        ("colleges" in text_lower and "indra ganesan" in text_lower)
    )
    if is_colleges_query:
        return CONSTITUENT_COLLEGES_TA if is_ta else CONSTITUENT_COLLEGES_EN

    # 9. Student Innovations
    is_innovations_query = (
        any(kw in text_lower for kw in INNOVATIONS_KEYWORDS_TA) or
        any(kw in text_lower for kw in INNOVATIONS_KEYWORDS_EN) or
        ("innovation" in text_lower or "innovations" in text_lower or ("student" in text_lower and "project" in text_lower))
    )
    if is_innovations_query:
        return STUDENT_INNOVATIONS_TA if is_ta else STUDENT_INNOVATIONS_EN

    # 10. How to Join the Lab
    is_join_query = (
        any(kw in text_lower for kw in JOIN_LAB_KEYWORDS_TA) or
        any(kw in text_lower for kw in JOIN_LAB_KEYWORDS_EN) or
        ("join" in text_lower and any(w in text_lower for w in ["lab", "igrid", "here", "how", "steps"]))
    )
    if is_join_query:
        return JOIN_LAB_TA if is_ta else JOIN_LAB_EN

    # 11. When the Lab Started / Inauguration
    is_lab_start_query = (
        any(kw in text_lower for kw in LAB_START_KEYWORDS_TA) or
        any(kw in text_lower for kw in LAB_START_KEYWORDS_EN) or
        (("lab" in text_lower or "igrid" in text_lower) and any(w in text_lower for w in ["started", "start", "inaugurat", "founded", "established", "thodang", "aaramb"])) or
        ("when" in text_lower and any(w in text_lower for w in ["lab", "igrid"]) and any(w in text_lower for w in ["start", "open", "inaugurat"]))
    )
    if is_lab_start_query:
        return LAB_START_TA if is_ta else LAB_START_EN

    # 12. Lab Purpose (What is the purpose of this lab?)
    is_lab_purpose_query = (
        any(kw in text_lower for kw in LAB_PURPOSE_KEYWORDS_TA) or
        any(kw in text_lower for kw in LAB_PURPOSE_KEYWORDS_EN) or
        (("lab" in text_lower or "ஆய்வக" in text_lower) and ("purpose" in text_lower or "perpose" in text_lower or "நோக்கம்" in text_lower or "edhukku" in text_lower or "why" in text_lower))
    )
    if is_lab_purpose_query:
        return LAB_PURPOSE_TA if is_ta else LAB_PURPOSE_EN

    # 12. Robot Purpose (iGrid Lab / why are you here)
    is_purpose_query = (
        any(kw in text_lower for kw in PURPOSE_KEYWORDS_TA) or
        any(kw in text_lower for kw in PURPOSE_KEYWORDS_EN) or
        any(w in text_lower for w in ["purpose", "perpose", "role", "igrid"]) or
        (("edhukku" in text_lower or "why" in text_lower or "enna vela" in text_lower or "enna panra" in text_lower) and any(w in text_lower for w in ["inga", "here", "lab"]))
    )
    if is_purpose_query:
        return PURPOSE_TA if is_ta else PURPOSE_EN

    # 13. Microcontrollers in Lab
    is_mc_query = (
        any(kw in text_lower for kw in LAB_MICROCONTROLLERS_KEYWORDS_TA) or
        any(kw in text_lower for kw in LAB_MICROCONTROLLERS_KEYWORDS_EN) or
        "microcontroller" in text_lower or
        "microcontoller" in text_lower or
        "micro controller" in text_lower or
        "மைக்ரோகண்ட்ரோலர்" in text_lower
    )
    if is_mc_query:
        return LAB_MICROCONTROLLERS_TA if is_ta else LAB_MICROCONTROLLERS_EN

    # 14. Electrical & Electronic Components
    is_comp_query = (
        any(kw in text_lower for kw in LAB_COMPONENTS_KEYWORDS_TA) or
        any(kw in text_lower for kw in LAB_COMPONENTS_KEYWORDS_EN) or
        ("electrical" in text_lower and ("component" in text_lower or "part" in text_lower or "sensor" in text_lower)) or
        ("electronic" in text_lower and ("component" in text_lower or "part" in text_lower or "sensor" in text_lower)) or
        ("components" in text_lower and any(w in text_lower for w in ["lab", "you have", "available", "electrical", "electronic", "here", "enna"]))
    )
    if is_comp_query:
        return LAB_COMPONENTS_TA if is_ta else LAB_COMPONENTS_EN

    # 15. Lab Equipments
    is_equip_query = (
        any(kw in text_lower for kw in LAB_EQUIPMENTS_KEYWORDS_TA) or
        any(kw in text_lower for kw in LAB_EQUIPMENTS_KEYWORDS_EN) or
        "equipment" in text_lower or
        "equipments" in text_lower or
        "உபகரணங்கள்" in text_lower or
        "கருவிகள்" in text_lower
    )
    if is_equip_query:
        return LAB_EQUIPMENTS_TA if is_ta else LAB_EQUIPMENTS_EN

    # 6. About AURA vs Casual Greetings
    about_ta = ["நீ யார்", "உன் பெயர் என்ன", "உன்னை பற்றி", "உங்களை பற்றி", "யார் நீ", "unna pathi", "nee yaar"]
    about_en = ["who are you", "introduce yourself", "what is your name", "tell me about yourself", "about yourself", "about you", "your application", "what can you do"]
    if any(kw in text_lower for kw in about_ta):
        return INTRO_TA
    if any(kw in text_lower for kw in about_en):
        return INTRO_TA if is_ta else INTRO_EN

    if is_ta and any(kw in text_lower for kw in ["வணக்கம்", "ஹலோ", "vanakkam"]):
        return SHORT_GREETING_TA
    if text_lower.strip("?!., ") in {"hi", "hello", "hey", "hi aura", "hello aura", "hey aura"}:
        return SHORT_GREETING_TA if is_ta else SHORT_GREETING_EN

    # 7. Memory (Hardware Specs)
    if is_ta and any(kw in text_lower for kw in MEMORY_KEYWORDS_TA):
        return MEMORY_TA
    if any(kw in text_lower for kw in MEMORY_KEYWORDS_EN):
        return MEMORY_TA if is_ta else MEMORY_EN

    return None


def main():
    parser = argparse.ArgumentParser(description="AURA Text Mode with Recognition Bridge")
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
    print("       🤖 AURA - TEXT MODE WITH SPOKEN MALE VOICE")
    print("       🗣️  Languages  : Tamil (தமிழ்), Tanglish & English")
    print("       🎙️  Voice Tone : GENTLE MALE VOICE (Puck)")
    print("       Type in English or Tamil, AURA will speak every answer!")
    print("       Type 'exit' or 'bye' to quit")
    print("=" * 65)

    speak_lock = threading.Lock()
    speaker = MaleVoiceSpeaker(client=client, tts_models=TTS_MODELS, male_voice_name=MALE_VOICE_NAME)
    greeter = PersonGreeter(
        speaker=speaker,
        memory_mgr=memory_mgr,
        client=client,
        primary_model=PRIMARY_MODEL,
        fallback_model=FALLBACK_MODEL,
        speak_lock=speak_lock,
        greeting_cooldown=args.greeting_cooldown,
    )
    bridge_server = None
    if args.bridge_port > 0:
        bridge_server = RecognitionBridgeServer(greeter=greeter, port=args.bridge_port)
        bridge_server.start()

    print("\n✅ [AURA READY] Waiting for text input and Campus Monitor events...")

    try:
        while True:
            try:
                user_input = input("\n👤 [YOU]: ").strip()
                if not user_input:
                    continue

                is_tamil = is_tamil_or_tanglish(user_input)
                lang = "ta" if is_tamil else "en"
                lang_label = "Tamil / Tanglish (தமிழ்)" if is_tamil else "English"
                print(f"📝 You said [{lang_label}]: {user_input}")

                cmd = check_commands(user_input, is_tamil)
                if cmd == "__EXIT__":
                    farewell = "போய் வருகிறேன்! விரைவில் சந்திப்போம்!" if is_tamil else "Goodbye! See you soon!"
                    with speak_lock:
                        speaker.speak(farewell, forced_lang=lang)
                    break

                if cmd:
                    with speak_lock:
                        speaker.speak(cmd, forced_lang=lang)
                    continue

                print("🔍 Asking Google Gemini AI...")
                answer = ask_gemini(user_input, is_tamil)
                with speak_lock:
                    speaker.speak(answer, forced_lang=lang)

            except (EOFError, KeyboardInterrupt):
                print("\n👋 Goodbye!")
                break
    finally:
        if bridge_server:
            bridge_server.stop()


if __name__ == "__main__":
    main()
