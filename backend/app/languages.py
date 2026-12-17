"""Finite, inspectable terminology expansion; not automatic translation."""
import re
import unicodedata

TERMS = {
    'हल्दी': 'turmeric', 'ಅರಿಶಿನ': 'turmeric', 'ಆಯುರ್ವೇದ': 'ayurveda', 'आयुर्वेद': 'ayurveda',
    'ರಕ್ತ': 'blood', 'रक्त': 'blood', 'ವಾತ': 'vata', 'वात': 'vata',
    'ಪಿತ್ತ': 'pitta', 'पित्त': 'pitta', 'ಕಫ': 'kapha', 'कफ': 'kapha',
    'ಪ್ರಕೃತಿ': 'prakriti', 'प्रकृति': 'prakriti', 'ನಾಡಿ': 'pulse', 'नाड़ी': 'pulse',
    'ಜೀರ್ಣ': 'digestion', 'पाचन': 'digestion', 'ವರದಿ': 'report', 'रिपोर्ट': 'report',
    'ಔಷಧ': 'medicine', 'दवा': 'medicine', 'ಭಾರತ': 'India', 'भारत': 'India',
}

def detect(text):
    if re.search(r'[\u0C80-\u0CFF]', text):
        return 'Kannada'
    if re.search(r'[\u0900-\u097F]', text):
        return 'Hindi'
    return 'English'

def expand(text):
    normalized = unicodedata.normalize('NFC', text)
    added = sorted({value for key, value in TERMS.items() if key in normalized})
    return normalized + ' ' + ' '.join(added)

MESSAGES = {
 'English': ('report check dossier', 'Human review required. Retrieved passages are report excerpts, not verified clinical findings.', 'The records are insufficient; no substantive conclusion is established.', 'Original report passages (not translated)'),
 'Hindi': ('रिपोर्ट जाँच', 'मानवीय समीक्षा आवश्यक है। प्राप्त अंश रिपोर्ट के हिस्से हैं, सत्यापित चिकित्सीय निष्कर्ष नहीं।', 'अभिलेख अपर्याप्त हैं; कोई ठोस निष्कर्ष स्थापित नहीं किया गया है।', 'मूल रिपोर्ट अंश (अनुवाद नहीं किया गया)'),
 'Kannada': ('ವರದಿ ಪರಿಶೀಲನೆ', 'ಮಾನವ ಪರಿಶೀಲನೆ ಅಗತ್ಯ. ಪಡೆದ ಪಠ್ಯಗಳು ವರದಿಯ ಭಾಗಗಳು, ಪರಿಶೀಲಿತ ವೈದ್ಯಕೀಯ ನಿರ್ಣಯಗಳಲ್ಲ.', 'ದಾಖಲೆಗಳು ಸಾಕಾಗುವುದಿಲ್ಲ; ಯಾವುದೇ ನಿರ್ಣಯವನ್ನು ಸ್ಥಾಪಿಸಲಾಗಿಲ್ಲ.', 'ಮೂಲ ವರದಿ ಪಠ್ಯಗಳು (ಅನುವಾದಿಸಲಾಗಿಲ್ಲ)'),
}
