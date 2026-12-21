"""Offline Hindi/English segmentation shared by both speech workers."""
import re

_ROMAN = dict(zip(
    "namaste haan nahi nahin kya kaise kaisa kaisi kab kyun kyu kahan kaha mujhe tum tumhe aap mera meri mere apna apne apni aaj kal abhi kaam karo kar karna karke diya dena doonga batao bata dikhao hai hain ho gaya gayi gaye tha thi theek thik achha accha bahut jaldi chahiye suna suno raha rahi rahe sakta sakti sakte poora pura hua hui bhejo kholo band".split(),
    "नमस्ते हाँ नहीं नहीं क्या कैसे कैसा कैसी कब क्यों क्यों कहाँ कहा मुझे तुम तुम्हें आप मेरा मेरी मेरे अपना अपने अपनी आज कल अभी काम करो कर करना करके दिया देना दूँगा बताओ बता दिखाओ है हैं हो गया गई गए था थी ठीक ठीक अच्छा अच्छा बहुत जल्दी चाहिए सुना सुनो रहा रही रहे सकता सकती सकते पूरा पूरा हुआ हुई भेजो खोलो बंद".split(),
    strict=True,
))
_ROMAN.update({
    "samajh": "समझ", "samjha": "समझा", "samjhao": "समझाओ", "karne": "करने",
    "karta": "करता", "karti": "करती", "karen": "करें", "karein": "करें",
    "khol": "खोल", "bhej": "भेज", "dikha": "दिखा", "likh": "लिख", "kardo": "कर दो", "kijiye": "कीजिए", "kuch": "कुछ",
    "baat": "बात", "baad": "बाद", "phir": "फिर", "fir": "फिर", "pehle": "पहले",
    "kaafi": "काफ़ी", "bahar": "बाहर", "zaroor": "ज़रूर", "zarurat": "ज़रूरत",
    "sahi": "सही", "galat": "ग़लत", "aapka": "आपका", "aapki": "आपकी",
    "aapke": "आपके", "tumhara": "तुम्हारा", "tumhari": "तुम्हारी", "hum": "हम",
    "humne": "हमने", "maine": "मैंने", "tumse": "तुमसे",
    "yeh": "यह", "woh": "वह", "isko": "इसको", "isme": "इसमें", "usko": "उसको",
    "wala": "वाला", "wali": "वाली", "wale": "वाले", "ab": "अब",
    "bataiye": "बताइए", "bataana": "बताना", "batana": "बताना", "dekh": "देख",
    "dekho": "देखो", "chal": "चल", "chalo": "चलो", "chalu": "चालू",
    "likho": "लिखो", "padho": "पढ़ो", "bolo": "बोलो", "bol": "बोल",
    "dhanyavaad": "धन्यवाद", "shukriya": "शुक्रिया", "baje": "बजे",
    "subah": "सुबह", "shaam": "शाम", "raat": "रात", "samay": "समय",
    "kitna": "कितना", "kitne": "कितने", "kitni": "कितनी", "chuka": "चुका",
    "gya": "गया", "hu": "हूँ", "hoon": "हूँ", "hoga": "होगा",
})
_HINTS = _ROMAN.keys() - {"band", "ho", "kar", "tha", "ab", "fir", "hum", "bol", "maine", "hu"}
_CONTEXT = {"ka": "का", "ki": "की", "ke": "के", "se": "से", "ko": "को",
            "aur": "और", "mein": "में", "bhi": "भी", "par": "पर", "ye": "ये", "wo": "वो", "main": "मैं"}


def phrases(text):
    words = re.findall(r"[ऀ-ॿ]+|[a-zA-Z]+|[^ऀ-ॿa-zA-Z]+", text)
    hindi = any(w.lower() in _HINTS or
                "ऀ" <= w[0] <= "ॿ" for w in words)
    language, phrase = None, ""
    for i, word in enumerate(words):
        # "do" is an English verb except after a Hindi imperative.
        if hindi and word.lower() == "do" and i >= 2 and words[i-2].lower() in (
            "kar", "khol", "bhej", "dikha", "bata", "de", "likh", "बता", "कर", "भेज"
        ):
            word = "दो"
        if hindi and not word.isupper():
            word = _ROMAN.get(word.lower(), _CONTEXT.get(word.lower(), word))
        current = "hi" if "ऀ" <= word[0] <= "ॿ" else "en" if word[0].isalpha() else None
        if current and language and language != current:
            yield language, phrase.strip()
            phrase = ""
        language = current or language
        phrase += word
    if phrase.strip():
        yield language or "en", phrase.strip()
