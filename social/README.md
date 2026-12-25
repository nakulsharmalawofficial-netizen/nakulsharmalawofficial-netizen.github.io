# सोशल मीडिया प्रोग्राम

खर्च ₹0। Instagram और LinkedIn पर अपने-आप, X पर एक टैप से।
सुबह 7 से रात 10 तक हर तीन घंटे में चलता है। हर platform पर दिन में ज़्यादा से ज़्यादा एक पोस्ट, सुबह 9 से रात 10 के बीच।
आम पोस्ट मंगलवार, गुरुवार, शनिवार को। मंज़ूर की हुई खबर किसी भी दिन, सबसे पहले।

## एक बार का सेटअप
1. `config.json` में `bar_council` और `enrolment_no` भरें। इनके बिना कुछ पोस्ट नहीं होता।
2. **Instagram:** अकाउंट Professional (Business या Creator) होना चाहिए। developers.facebook.com पर app बनाएँ, Instagram product जोड़ें, publishing की अनुमति दें और अपने अकाउंट का token बनाएँ।
3. **LinkedIn:** developer.linkedin.com पर app बनाएँ (इसके लिए एक LinkedIn Page चाहिए)। "Share on LinkedIn" और "Sign in with LinkedIn using OpenID Connect" जोड़ें। Token generator में openid, profile, w_member_social चुनकर token बनाएँ।
4. GitHub में Settings → Secrets and variables → Actions में दो secret खुद डालें: `IG_TOKEN`, `LI_TOKEN`। Token किसी फ़ाइल या chat में कभी न लिखें।
5. `config.json` में `token_date` में token बनाने की तारीख लिखें, जैसे `2026-12-26`। Token 60 दिन चलते हैं। 50 दिन पर याद दिलाया जाएगा।

## पोस्ट को मंज़ूरी
`posts.json` पढ़ें। पोस्ट 1 से 6 ठीक लगें तो `config.json` में `approved_upto` को 6 करें। 0 का मतलब सब रुका हुआ है।

## अपनी आवाज़ और फोटो वाला वीडियो
- पोस्ट का `script` पढ़कर रिकॉर्ड करें और `voice/1.m4a` नाम से डालें (पोस्ट 1 के लिए)। वीडियो अपने-आप बनेगा और Instagram पर Reel जाएगी।
- फोटो `photo.jpg` नाम से डालें। बैंड, गाउन या कोर्ट वाली फोटो न लें।
- यह repository public है, इसलिए यहाँ डाली आवाज़ और फोटो सब देख सकते हैं।

## विषय
`topics.md` में हर बार नई सूची बनती है कि लोग Google पर क्या खोज रहे हैं।

## खबरें
- `news.py` LiveLaw, Bar and Bench, SCC Online, The Hindu, Hindustan Times, Indian Express, आज तक, दैनिक भास्कर और BBC की मुफ़्त फ़ीड पढ़ता है। सूची `news.md` में बनती है।
- रोज़ का Claude scheduled task उसमें से एक खबर चुनकर, जाँचकर पोस्ट लिखता है और "News post: ..." नाम से Pull Request खोलता है (`news-task-prompt.md`)।
- **Merge = मंज़ूरी।** तीन दिन में Merge न हो तो वह पोस्ट कभी नहीं जाती।
