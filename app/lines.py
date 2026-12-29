"""Everything Foresight says, in Telugu and English. Short, because people are scared and lines are bad."""

NAMES = {"Lakshmi": "లక్ష్మి", "Appa Rao": "అప్పారావు", "Nookaraju family": "నూకరాజు", "Mary": "మేరీ", "Kondamma": "కొండమ్మ",
         "Salim": "సలీం", "Yesu Babu": "యేసుబాబు", "Ganga": "గంగ", "Divya": "దివ్య", "Prasad": "ప్రసాద్", "Fatima": "ఫాతిమా",
         "Simhachalam": "సింహాచలం", "Ravi": "రవి", "Sita": "సీత", "Kiran": "కిరణ్", "Ganesh": "గణేష్", "Anitha": "అనిత"}
VEHICLES = {"car": ("కారు", "car"), "auto": ("ఆటో", "auto"), "bike": ("బైక్", "bike"), "boat": ("పడవ", "boat")}
NEED_TE = {"labour": "పురిటి నొప్పులు", "breathing": "ఊపిరి ఇబ్బంది", "hurt": "దెబ్బ తగిలింది", "water": "ఇంట్లోకి నీళ్ళు వచ్చాయి",
           "trapped": "ఇరుక్కుపోయారు", "silent": "ఫోన్ లో మాట్లాడట్లేదు", "walk": "షెల్టర్ కి నడవలేరు", "medicine": "మందులు కావాలి", "supplies": "తిండి, తాగే నీళ్ళు తక్కువగా ఉన్నాయి",
           "other": "సహాయం కావాలి", "ride": "వెళ్ళడానికి బండి లేదు", "route": "షెల్టర్ కి ఇంకా చేరలేదు", "door": "ఫోన్ కి సమాధానం లేదు"}

LINES = {
    "ask": ("ఇది డ్రిల్ మాత్రమే. {name} గారు, నేను ఫోర్‌సైట్ అనే AI assistant ని. ఈ రాత్రి తుఫాను వస్తోంది అనుకోండి. మీరు సేఫ్ ఆ? సేఫ్ అయితే ఒకటి నొక్కండి. సహాయం కావాలంటే రెండు నొక్కండి. లేదా మాట్లాడండి.",
            "This is only a drill. {name}, I'm Foresight, an AI assistant. Imagine a cyclone is coming tonight. Are you safe? Press 1 if you are safe, or 2 if you need help. Or just tell me."),
    "again": ("{name} గారు, వినిపిస్తోందా? సేఫ్ అయితే ఒకటి, సహాయం కావాలంటే రెండు నొక్కండి.",
              "{name}, can you hear me? Press 1 if you are safe, 2 if you need help."),
    "unclear": ("సరిగ్గా వినిపించలేదు. సేఫ్ అయితే ఒకటి, సహాయం కావాలంటే రెండు నొక్కండి.",
                "Sorry, I didn't catch that. Press 1 if you are safe, 2 if you need help."),
    "sure": ("ఒక్కసారి సరిచూస్తా. మీకు ఇప్పుడు సహాయం కావాలా? వద్దంటే ఒకటి, కావాలంటే రెండు.",
             "Let me make sure. Do you need help right now? Press 1 for no, 2 for yes."),
    "need": ("సరే, నేను ఉన్నాను. ఏమైంది? ఊపిరి ఇబ్బంది అయితే ఒకటి, ఇంట్లోకి నీళ్ళు వస్తే రెండు, నడవలేకపోతే మూడు, ఇంకేదైనా అయితే నాలుగు.",
             "Okay, I'm with you. What happened? Press 1 for breathing trouble, 2 for water in the house, 3 if you can't walk, 4 for anything else."),
    "safe": ("చాలా మంచిది. లోపలే ఉండండి, కిటికీలకి దూరంగా ఉండండి. ఏదైనా అయితే నాకు చెప్పండి.",
             "That's good. Stay inside and keep away from windows. If anything changes, tell me."),
    "move": ("మంచిది. కానీ ఈ రాత్రి మీ ఇంటి దాకా సముద్రం నీళ్ళు రావచ్చు. స్కూల్ షెల్టర్ కి వస్తారా? వస్తే ఒకటి, రాలేకపోతే రెండు నొక్కండి. లేదా మాట్లాడండి.",
             "Good. But sea water may reach your house tonight. Will you come to the school shelter? Press 1 for yes, 2 if you can't. Or just tell me."),
    "why": ("సరే, మిమ్మల్ని ఎవరూ బలవంతం చేయరు. ఏం ఆపుతోందో చెప్తారా? పశువులు అయితే ఒకటి, దొంగల భయం అయితే రెండు, నడవలేని వాళ్ళు ఉంటే మూడు, బండి లేకపోతే నాలుగు, ఇంకేదైనా అయితే ఐదు.",
            "That's okay, nobody will force you. What is stopping you? Press 1 for animals, 2 if you worry about theft, 3 if somebody can't walk, 4 if you have no vehicle, 5 for anything else."),
    "stay": ("సరే, నిర్ణయం మీదే. మీరు చెప్పింది ఆఫీసర్ గారికి ఇప్పుడే చెప్తున్నా. నీళ్ళు వస్తే, లేదా మనసు మారితే, వెంటనే నాకు చెప్పండి.",
             "Okay, it is your decision. I'm telling the officer exactly what you said. If water comes, or you change your mind, tell me at once."),
    "answer": ("ఆఫీసర్ గారి నుంచి మీకు సమాధానం వచ్చింది. {answer} ఇప్పుడు షెల్టర్ కి వస్తారా? వస్తే ఒకటి, రాకపోతే రెండు.",
               "The officer has answered you. {answer} Will you come to the shelter now? Press 1 for yes, 2 for no."),
    "stay_final": ("సరే, అర్థమైంది. మీరు ఇంట్లోనే ఉన్నారని ఆఫీసర్ గారికి తెలుసు. సహాయం కావాలంటే రెండు నొక్కండి.",
                   "Okay, I understand. The officer knows you are at home. If you need help, press 2."),
    "go_now": ("చాలా మంచిది. మందులు, కాగితాలు, ఫోన్ తీసుకోండి. జాగ్రత్తగా వెళ్ళండి. షెల్టర్ కి చేరాక ఒకటి నొక్కండి.",
               "Very good. Take your medicines, papers and phone, and go carefully. When you reach the shelter, press 1."),
    "reached": ("షెల్టర్ కి చేరారా? చేరితే ఒకటి, సహాయం కావాలంటే రెండు నొక్కండి.",
                "Have you reached the shelter? Press 1 if you have, 2 if you need help."),
    "at_shelter": ("చాలా సంతోషం. మీరు షెల్టర్ లో ఉన్నారని రాసుకున్నాను.", "I'm so glad. I've marked you as reached at the shelter."),
    "help": ("అర్థమైంది, {need}. దగ్గర్లో ఉన్న వాళ్ళని ఇప్పుడే వెతుకుతున్నా. ధైర్యంగా ఉండండి.",
             "I understand: {need}. I'm finding the nearest volunteer now. Stay calm, I'm here."),
    "coming": ("{who} {vehicle} లో వస్తున్నారు, సుమారు {minutes} నిమిషాలు. వీలైతే తలుపు గడి తీసి ఉంచండి.",
               "{who} is coming by {vehicle}, about {minutes} minutes. If you can, keep the door unlocked."),
    "rescue": ("మీ కోసం సహాయ బృందాన్ని వీలైనంత త్వరగా పంపిస్తున్నాం. {who} {vehicle} లో వస్తున్నారు, సుమారు {minutes} నిమిషాలు. వీలైతే తలుపు గడి తీసి ఉంచండి.",
               "We are sending rescue to you as soon as possible. {who} is coming by {vehicle}, about {minutes} minutes. If you can, keep the door unlocked."),
    "calm": ("ధైర్యంగా ఉండండి, మీరు ఒంటరిగా లేరు. మీ ఇల్లు ఆఫీసర్ గారికి కనిపిస్తోంది. మీ ఫోన్ ఖాళీగా ఉండాలి, అందుకే ఇప్పుడు కాల్ ముగిస్తున్నాను.",
             "Be brave, you are not alone. The officer can see your home. I'm ending this call now, so your phone stays free."),
    "comer": ("{who} మీ దగ్గరికి సహాయానికి వస్తున్న వాలంటీర్.", "{who} is the volunteer who is coming to help you."),
    "changed": ("{old} రాలేకపోతున్నారు. కంగారు పడకండి, {who} {vehicle} లో వస్తున్నారు, సుమారు {minutes} నిమిషాలు.",
                "{old} can't make it. Don't worry, {who} is coming by {vehicle}, about {minutes} minutes."),
    "neighbour": ("ఇంకో చిన్న సహాయం. మీ పక్కింటి {other} గారి నుంచి సమాధానం లేదు. వాళ్ళు సేఫ్ ఆ? సేఫ్ అయితే ఒకటి, సహాయం కావాలంటే రెండు, తెలియకపోతే మూడు. మీకు సేఫ్ అయితేనే చూడండి.",
                  "One small favour. I can't reach {other} next door. Are they safe? Press 1 for safe, 2 if they need help, 3 if you don't know. Only look if it is safe for you."),
    "neighbour_thanks": ("చాలా థాంక్స్. మిగతాది నేను చూసుకుంటా.", "Thank you so much. I'll take it from here."),
    "arrived": ("{who} వచ్చేశారు. ఇక మీరు ఒంటరిగా లేరు.", "{who} is at your door. You are not alone now."),
    "offer": ("ఇది డ్రిల్. {who} గారు, {home} గారి ఇంటికి వెళ్ళగలరా? {need}. సుమారు {minutes} నిమిషాలు. వెళ్తే ఒకటి, కుదరకపోతే రెండు.",
              "This is a drill. {who}, can you go to {home}'s house? {need}. About {minutes} minutes. Press 1 for yes, 2 for no."),
    "food": ("చాలా మంచిది. ఈ రాత్రికి సరిపడా బియ్యం, తాగే నీళ్ళు, మందులు ఉన్నాయా? ఉంటే ఒకటి, లేకపోతే రెండు నొక్కండి.",
             "That's good. Do you have enough rice, drinking water and medicines for tonight? Press 1 for yes, 2 for no."),
    "short": ("ఏది తక్కువగా ఉంది? బియ్యం అయితే ఒకటి, నీళ్ళు అయితే రెండు, మందులు అయితే మూడు నొక్కండి.",
              "What is short? Press 1 for rice, 2 for water, 3 for medicines."),
    "go": ("థాంక్స్. జాగ్రత్తగా వెళ్ళండి. చేరాక నొక్కండి.", "Thank you. Go carefully, and tap when you reach."),
}


# The same questions on a spoken call. Nobody says "press 1" to a friend.
TALK = {
    "ask": ("నమస్తే {name} గారు. ఇది డ్రిల్ మాత్రమే. నేను ఫోర్‌సైట్, AI assistant ని. ఈ రాత్రి తుఫాను వస్తోంది అనుకుందాం. మీరు, ఇంట్లో వాళ్ళు అందరూ సేఫ్ ఆ?",
            "Hello {name}. This is only a drill. I'm Foresight, an AI assistant. Let's imagine a cyclone is coming tonight. Are you and everyone at home safe?"),
    "again": ("{name} గారు, వినిపిస్తోందా? మీరు సేఫ్ ఆ?", "{name}, can you hear me? Are you safe?"),
    "unclear": ("సారీ, సరిగ్గా వినిపించలేదు. ఇంకోసారి చెప్తారా?", "Sorry, I didn't catch that. Could you say it once more?"),
    "sure": ("ఒక్క నిమిషం, సరిచూసుకుంటా. మీకు ఇప్పుడు సహాయం కావాలా?", "Just let me make sure. Do you need help right now?"),
    "need": ("మీ కోసం సహాయం ఏర్పాటు చేస్తున్నాను. ఏమైంది, చెప్పండి?", "I'm arranging help for you now. Tell me, what happened?"),
    "move": ("మంచిది. కానీ ఈ రాత్రి మీ ఇంటి దాకా సముద్రం నీళ్ళు రావచ్చు. స్కూల్ షెల్టర్ కి వస్తారా?",
             "Good. But sea water may reach your house tonight. Will you come to the school shelter?"),
    "why": ("సరే, మిమ్మల్ని ఎవరూ బలవంతం చేయరు. కానీ ఏం ఆపుతోందో చెప్తారా?", "That's okay, nobody will force you. But can you tell me what is stopping you?"),
    "answer": ("ఆఫీసర్ గారు మీకు సమాధానం పంపారు. {answer} ఇప్పుడు షెల్టర్ కి వస్తారా?", "The officer has answered you. {answer} Will you come to the shelter now?"),
    "stay_final": ("సరే, అర్థమైంది. మీరు ఇంట్లోనే ఉన్నారని ఆఫీసర్ గారికి తెలుసు. సహాయం కావాలంటే ఎప్పుడైనా చెప్పండి.",
                   "Okay, I understand. The officer knows you are at home. If you need help, tell me any time."),
    "go_now": ("చాలా మంచిది. మందులు, కాగితాలు, ఫోన్ తీసుకోండి. జాగ్రత్తగా వెళ్ళండి. షెల్టర్ కి చేరాక నాకు చెప్పండి.",
               "Very good. Take your medicines, papers and phone, and go carefully. Tell me when you reach the shelter."),
    "reached": ("షెల్టర్ కి చేరారా?", "Have you reached the shelter?"),
    "neighbour": ("ఇంకో చిన్న సహాయం. మీ పక్కింటి {other} గారి నుంచి సమాధానం లేదు. మీకు సేఫ్ అయితేనే చూడండి. వాళ్ళు సేఫ్ ఆ?",
                  "One small favour. I can't reach {other} next door. Only look if it is safe for you. Are they safe?"),
    "food": ("చాలా మంచిది. ఈ రాత్రికి సరిపడా బియ్యం, తాగే నీళ్ళు, మందులు ఉన్నాయా?", "That's good. Do you have enough rice, drinking water and medicines for tonight?"),
    "short": ("అర్థమైంది. ఏది తక్కువగా ఉంది, బియ్యమా, నీళ్ళా, మందులా?", "I understand. What is short: rice, water or medicines?"),
}

# After the AI has answered in its own words, only what must be said word for word.
AFTER = {
    "food": ("ఈ రాత్రికి సరిపడా బియ్యం, తాగే నీళ్ళు, మందులు ఉన్నాయా?", "Do you have enough rice, drinking water and medicines for tonight?"),
    "safe": ("లోపలే ఉండండి, కిటికీలకి దూరంగా. ఏదైనా అయితే నాకు చెప్పండి.", "Stay inside, away from windows. If anything changes, tell me."),
    "move": ("ఒక్క విషయం. ఈ రాత్రి మీ ఇంటి దాకా సముద్రం నీళ్ళు రావచ్చు. స్కూల్ షెల్టర్ కి వస్తారా?", "One thing. Sea water may reach your house tonight. Will you come to the school shelter?"),
    "help": ("దగ్గర్లో ఉన్న వాళ్ళని ఇప్పుడే వెతుకుతున్నాను. లైన్ లోనే ఉండండి.", "I'm finding the nearest volunteer right now. Stay on the line."),
    "go_now": ("మందులు, కాగితాలు, ఫోన్ తీసుకుని జాగ్రత్తగా వెళ్ళండి. షెల్టర్ కి చేరాక నాకు చెప్పండి.", "Take your medicines, papers and phone, and go carefully. Tell me when you reach the shelter."),
    "stay": ("మీరు చెప్పింది ఆఫీసర్ గారికి ఇప్పుడే చెప్తున్నా. నీళ్ళు వస్తే, లేదా మనసు మారితే, వెంటనే నాకు చెప్పండి.", "I'm telling the officer exactly what you said. If water comes, or you change your mind, tell me at once."),
}
# Here the AI's own answer may take the place of the whole line.
OPEN = {"unclear", "again", "need", "why", "reached", "who", "real", "pack", "where", "scared", "other", "wait", "finding", "bye", "here"}

# Things people ask in the middle of a call. Written here, so the AI cannot make up an answer.
ASIDES = {
    "who": ("నేను ఫోర్‌సైట్, ఒక AI assistant ని, మనిషిని కాదు. ప్రతి ఇంటినీ అడిగి ఆఫీసర్ గారికి చెప్తాను.", "I'm Foresight, an AI assistant, not a person. I check on every home and tell the officer."),
    "real": ("లేదు, ఇది ప్రాక్టీస్ డ్రిల్ మాత్రమే. నిజమైన తుఫాను హెచ్చరిక కాదు.", "No, this is only a practice drill. It is not a real cyclone warning."),
    "pack": ("మందులు, ముఖ్యమైన కాగితాలు, ఫోన్, చార్జర్, తాగే నీళ్ళు తీసుకోండి.", "Take your medicines, important papers, phone, charger and drinking water."),
    "where": ("ఈ డ్రిల్ లో షెల్టర్ అంటే మీ ఊరి స్కూల్.", "In this drill, the shelter is the village school."),
    "scared": ("భయపడకండి, నేను మీతోనే ఉన్నాను.", "Don't be scared, I'm right here with you."),
    "other": ("అది నాకు ఖచ్చితంగా తెలియదు. మీ ప్రశ్న ఆఫీసర్ గారికి ఇప్పుడే చెప్తున్నా.", "I don't know that for sure. I'm passing your question to the officer now."),
    "wait": ("పర్వాలేదు, నిదానంగా. నేను లైన్ లోనే ఉంటాను.", "No problem, take your time. I'll stay on the line."),
    "finding": ("మీ కోసం దగ్గర్లో ఉన్న వాళ్ళని వెతుకుతున్నాను. లైన్ లోనే ఉండండి.", "I'm finding somebody near you right now. Stay on the line."),
    "bye": ("సరే, జాగ్రత్తగా ఉండండి. ఏదైనా అయితే నాకు చెప్పండి.", "Okay, take care. If anything changes, tell me."),
    "moment": ("ఒక్క క్షణం.", "One moment."),
    "near": ("{other} గారి ఇంటికి వెళ్ళే మనిషిని ఇప్పుడే వెతుకుతున్నాను.", "I'm finding somebody to go to {other}'s house right now."),
    "which": ("ఎవరింట్లో? {a} గారా, {b} గారా?", "Whose house is it, {a} or {b}?"),
    "here": ("నేను వింటున్నాను. సహాయం కావాలంటే చెప్పండి.", "I'm listening. Tell me if you need help."),
}
# Back to the question, in a few words.
BACK = {
    "food": ("మరి, ఈ రాత్రికి తినడానికి, తాగడానికి సరిపడా ఉన్నాయా?", "So, do you have enough to eat and drink for tonight?"),
    "short": ("మరి, ఏది తక్కువగా ఉంది?", "So, what is short?"),
    "self": ("మరి, మీరు సేఫ్ ఆ?", "So, are you safe?"), "need": ("ఇప్పుడు చెప్పండి, ఏమైంది?", "Now tell me, what happened?"),
    "sure": ("మరి, మీకు సహాయం కావాలా?", "So, do you need help?"), "move": ("మరి, షెల్టర్ కి వస్తారా?", "So, will you come to the shelter?"),
    "why": ("మరి, ఏం ఆపుతోంది?", "So, what is stopping you?"), "reached": ("షెల్టర్ కి చేరాక చెప్పండి.", "Tell me when you reach the shelter."),
    "neighbour": ("మరి, మీ పక్కింటి వాళ్ళు సేఫ్ ఆ?", "So, are your neighbours safe?"),
}


# What an officer can promise, by reason. Foresight never offers these by itself: the officer must choose one.
ANSWERS = {
    "animals": [("షెల్టర్ పక్కన పశువులకి షెడ్ ఉంది, వాటిని కూడా తీసుకురండి.", "There is a shed for animals beside the shelter. Bring them with you."),
                ("పశువుల డాక్టర్ బృందం రేపు ఉదయం వస్తుంది. వాటిని కట్టేయకుండా, ఎత్తైన చోట వదలండి.", "The animal team will visit tomorrow morning. Untie them and leave them on high ground.")],
    "theft": [("ఈ రాత్రి మీ వీధిలో పోలీసులు తిరుగుతుంటారు.", "Police will patrol your street tonight."),
              ("విలువైన వస్తువులు షెల్టర్ ఆఫీసు గదిలో తాళం వేసి పెట్టుకోవచ్చు.", "You can lock your valuables in the shelter office.")],
    "other": [("మీ దగ్గరికి ఒక అధికారి వచ్చి మాట్లాడతారు.", "An officer will come and talk to you.")],
}


def name(who: str, lang: str) -> str:
    return NAMES.get(who, who) if lang == "te" else who.removesuffix(" family") + ("'s family" if who.endswith(" family") else "")


def fixed(lang: str) -> list[str]:
    """Every line of a spoken call that has no name or number in it. These are made once and wait on the phone."""
    every = {**ASIDES, **LINES, **TALK}
    first = ["safe", "need", "move", "go_now", "why", "unclear", "sure", "stay", "who", "other", "here", "bye", "finding", "wait"]
    keys = [*first, *(k for k in every if k not in first and k not in ("go", "moment"))]
    help_ = [line("help", lang, True, need=n) for n in ("breathing", "labour", "trapped", "water", "walk", "hurt", "medicine", "supplies")]
    return [*help_[:1], *(every[k][0 if lang == "te" else 1] for k in keys if "{" not in every[k][1]), *(x[0 if lang == "te" else 1] for x in (*AFTER.values(), *BACK.values())), *help_[1:]]


def line(key: str, lang: str, talk: bool = False, after: bool = False, **parts) -> str:
    te = lang == "te"
    for part in ("name", "other", "who", "old", "home", "a", "b"):
        if part in parts:
            parts[part] = name(parts[part], lang)
    if "answer" in parts:
        parts["answer"] = parts["answer"][lang]
    if "vehicle" in parts:
        parts["vehicle"] = VEHICLES[parts["vehicle"]][0 if te else 1]
    if key == "help" and talk and parts.get("need") == "other":
        return AFTER["help"][0 if te else 1]
    if "need" in parts:
        from app.world import NEEDS
        need = parts["need"]
        parts["need"] = NEED_TE[need] if te else NEEDS[need][1] if key == "offer" else NEEDS[need][1].lower()
    words = {**ASIDES, **LINES, **(TALK if talk else {}), **(AFTER if after else {})}
    if key.startswith("back:"):
        return BACK[key[5:]][0 if te else 1]
    return words[key][0 if te else 1].format(**parts)
