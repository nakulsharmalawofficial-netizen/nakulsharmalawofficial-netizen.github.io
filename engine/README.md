# Nakul Sharma, Advocate: Personal Brand Engine

> **पहले से तैयार:** 5 लेख (`content/approved/`), 10 Shorts स्क्रिप्ट और 5 LinkedIn posts
> (`content/social/`), LinkedIn, YouTube, Instagram और Google Business Profile का text
> (`brand-kit/profiles.md`), और 30 दिन का plan (`brand-kit/30-day-launch-plan.md`)।
> Website पर डालने से पहले 5 लेख खुद पढ़कर जाँच लें।

यह एक ऑटोमेटिक सिस्टम है जो रोज़ यह काम करता है:

1. पता लगाता है कि दिल्ली में लोग कौन से कानूनी सवाल सर्च कर रहे हैं।
2. उन सवालों पर English में साफ़ और सही जानकारी वाले लेख लिखता है।
3. हर लेख को **BCI Rule 36** के हिसाब से जाँचता है।
4. Google और AI search के लिए SEO जोड़ता है।
5. **आपकी मंज़ूरी के बाद** लेख वेबसाइट पर डालता है और आपके लिए YouTube Shorts / Reels की स्क्रिप्ट, LinkedIn post और X thread बनाता है।

> ⚖️ कुछ भी **अपने-आप publish नहीं होता।** हर लेख पर आख़िरी फ़ैसला आपका है।

---

## 🆓 FREE MODE: ₹0 खर्च (अभी यही चालू है)

`config/brand.yaml` में `budget: free` है, इसलिए कोई API key नहीं चाहिए और कोई पैसा नहीं लगता।

| काम | कैसे होता है | खर्च |
|---|---|---|
| Topics | 30 तैयार topics पहले से system में हैं | ₹0 |
| लेख लिखना | system तैयार prompt बनाता है, आप उसे किसी free AI chat (claude.ai, Gemini, ChatGPT) में paste करते हैं | ₹0 |
| BCI जाँच | आपके computer पर शब्दों की जाँच होती है, साथ में पुराने IPC/CrPC के हवाले भी पकड़े जाते हैं | ₹0 |
| SEO, FAQ schema, sitemap | आपके computer पर बनते हैं | ₹0 |
| Website | GitHub Pages: nakulsharmalawofficial-netizen.github.io | ₹0 |
| Shorts स्क्रिप्ट | system prompt बनाता है, आप free AI chat में paste करते हैं | ₹0 |

**Free mode का हर लेख कैसे बनता है (लगभग 10 मिनट):**

पहली बार topics load करें:

```bash
python pipeline.py seed
```

अगले लेख का prompt बनवाएँ:

```bash
python pipeline.py prompt
```

1. `content/prompts/<slug>.txt` खोलें और पूरा text copy करें।
2. claude.ai (free), gemini.google.com या chatgpt.com में paste करें।
3. AI का जवाब `content/inbox/<slug>.md` नाम से save करें।

जवाब को draft में बदलें:

```bash
python pipeline.py import
```

Draft पढ़ें। ऊपर `please_verify` में जो बातें लिखी हैं उन्हें खुद जाँचें। फिर approve करें:

```bash
python pipeline.py approve <slug>
```

आपका अपना कोई सवाल हो, जैसे किसी client ने पूछा हो:

```bash
python pipeline.py prompt --topic "Can a bank freeze my salary account for a loan default?" --area banking-drt-sarfaesi
```

> Free AI chat web पर जाँच नहीं करती, इसलिए section नंबर और judgments आपको खुद जाँचने होंगे। Free mode में यही सबसे ज़रूरी step है।

बाद में बजट हो तो `budget: economy` करके पूरा system automatic हो जाता है (नीचे देखें)।

---

## एजेंट

| एजेंट | फ़ाइल | काम |
|---|---|---|
| Orchestrator | `pipeline.py` | सब एजेंट्स को क्रम से चलाता है |
| Research | `agents/research.py` | web search से ट्रेंडिंग सवाल और नए judgments ढूँढता है |
| Writer | `agents/writer.py` | 1,200–1,800 शब्दों का लेख लिखता है, कानून web पर verify करके |
| Compliance | `agents/compliance.py` | BCI Rule 36 और कानूनी accuracy जाँचता है, गलतियाँ ठीक करता है |
| SEO / GEO | `agents/seo.py` | Title, description, keywords, FAQ schema और AI-quotable summary बनाता है |
| Social / Video | `agents/social.py` | 2 Shorts स्क्रिप्ट, LinkedIn post और X thread बनाता है |
| Website | `site_builder/build.py` | पूरी वेबसाइट बनाता है: BCI disclaimer popup, sitemap, schema, `llms.txt` |

सभी एजेंट Claude Opus 5.5 पर चलते हैं। अगर Claude किसी request को मना करे तो वह अपने-आप दूसरे model पर चली जाती है (server-side fallback)।

---

## पहली बार सेटअप (एक बार)

**1. Python 3.10+ install करें, फिर:**

```bash
pip install -r requirements.txt
```

**2. Claude API key लें** (https://platform.claude.com) और `.env` फ़ाइल बनाएँ:

```bash
cp .env.example .env
```

फिर `.env` खोलकर `ANTHROPIC_API_KEY=` के आगे अपनी key लिखें।

**3. `config/brand.yaml` भरें:** domain, email, LinkedIn और YouTube links (जहाँ `TODO` लिखा है)।

**4. `site_builder/pages/about.md` में** अपनी शिक्षा और enrollment का साल तथ्यात्मक रूप से लिखें। इसमें rankings या case results न डालें।

---

## रोज़ का काम (आपका 15 मिनट)

**नए लेख के ड्राफ़्ट बनवाएँ** (paid mode में; free mode में यह काम scheduled task करता है):

```bash
python pipeline.py daily
```

**देखें कौन से ड्राफ़्ट तैयार हैं:**

```bash
python pipeline.py list
```

**ड्राफ़्ट पढ़ें:** `content/drafts/<slug>.md` खोलें। ऊपर `review.please_verify` में वे बातें होंगी जिन्हें आपको खुद जाँचना है, जैसे section नंबर, limitation period या case citation।

**ठीक लगे तो approve करें.** इससे Shorts स्क्रिप्ट भी बन जाती है:

```bash
python pipeline.py approve <slug>
```

**या reject करें:**

```bash
python pipeline.py reject <slug>
```

**वेबसाइट बनाएँ:**

```bash
python pipeline.py build
```

Approve के बाद `content/social/<slug>.md` में आपकी video स्क्रिप्ट मिलेगी। उसे phone पर record करके YouTube Shorts, Instagram Reels और LinkedIn पर डालें।

---

## Website और अपने-आप चलने वाला system (live)

- **Website:** https://nakulsharmalawofficial-netizen.github.io (GitHub Pages, `main` branch की root से)।
- यह `engine/` फ़ोल्डर content बनाता है। `python pipeline.py publish` website को repository की root में copy करता है।
- **हर सोमवार, बुधवार और शुक्रवार सुबह 10:47 बजे (IST)** Claude Code का scheduled task चलता है। यह एक नया लेख, उसकी Shorts स्क्रिप्ट और posts बनाकर GitHub पर **"Review: …" नाम से Pull Request** खोलता है। इसका prompt `automation/scheduled-task-prompt.md` में है।
- **आपका काम:** Pull Request खोलें, लेख पढ़ें, बताए गए तथ्य जाँचें, और फिर **Merge** करें। Merge करते ही 1–2 मिनट में लेख live हो जाएगा। लेख नहीं चाहिए तो **Close** करें।
- यह task आपके मौजूदा Claude plan पर चलता है, इसलिए API का कोई अलग खर्च नहीं है।

---

## BCI सुरक्षा कैसे काम करती है

- हर एजेंट के prompt में Rule 36 के नियम लिखे हैं (`agents/common.py` → `BCI_RULES`)।
- Compliance agent हर लेख और हर स्क्रिप्ट को दोबारा जाँचता है।
- एक regex जाँच भी है जो "best", "guarantee", "free consultation" जैसे शब्द पकड़ती है।
- वेबसाइट पर entry disclaimer popup और हर लेख के नीचे "not legal advice" लिखा है।
- Enrollment नंबर और पता वेबसाइट पर नहीं डाला गया है।
- **अंतिम ज़िम्मेदारी आपकी है।** Approve से पहले हर लेख ज़रूर पढ़ें।

---

## खर्च कम करने के switch (`config/brand.yaml`)

| Setting | क्या करता है |
|---|---|
| `budget: economy` (default) | लेख Sonnet 5.5 लिखता है, छोटे काम Haiku 5.5 करता है, web search कम होती है |
| `budget: standard` | लेख और compliance Opus 5.5 करता है, बाकी काम Sonnet/Haiku |
| `budget: premium` | हर काम Opus 5.5 करता है (सबसे महँगा) |
| `run_on_days: [mon, wed, fri]` | हफ़्ते में 3 लेख। `[]` करने पर हर दिन |
| `social_pack_on_approve: false` | Shorts स्क्रिप्ट सिर्फ़ तब बनती है जब आप `python pipeline.py social <slug>` चलाएँ |

## अनुमानित खर्च (मोटा अंदाज़ा, असली बिल से मिलान ज़रूर करें)

| Mode | प्रति लेख | महीना (हफ़्ते में 3 लेख) | महीना (रोज़ 1 लेख) |
|---|---|---|---|
| economy | ~₹40–80 | ~₹500–1,000 | ~₹1,200–2,400 |
| standard | ~₹80–150 | ~₹1,000–2,000 | ~₹2,500–4,500 |
| premium | ~₹130–250 | ~₹1,700–3,300 | ~₹4,000–7,500 |

- Hosting: GitHub Pages पर मुफ़्त।
- Domain: लगभग ₹800–2,500 साल।
- खर्च पर सीमा लगाने के लिए platform.claude.com पर **monthly spend limit** ज़रूर सेट करें।

---

## अगले चरण (Phase 2)

- Google Business Profile सेटअप (सिर्फ़ तथ्यात्मक जानकारी के साथ)
- Typefully से LinkedIn और X पोस्ट अपने-आप schedule करना
- Quora और Reddit के जवाबों के ड्राफ़्ट (पोस्ट आप खुद करेंगे)
- Search Console से हर हफ़्ते की analytics रिपोर्ट
- WhatsApp intake bot, DPDP Act के अनुसार
