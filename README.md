# AI Interviewer 🎙️ [Rime Voice Edition]

A real-time, **voice-native AI mock interview agent** powered by **Rime TTS** (`mistv2`/`mistv3`), designed for low-latency conversational interviews with **instant audio barge-in interruption and adaptive recovery**.

![Status](https://img.shields.io/badge/Status-Voice_Native-success)
![TTS](https://img.shields.io/badge/TTS-Rime_Mist_v2-purple)
![Interruption](https://img.shields.io/badge/Barge--In_Cutoff-<200ms-brightgreen)
![Tech](https://img.shields.io/badge/Tech-Flask%20%7C%20Web_Speech%20%7C%20Glassmorphism-blue)

---

## 🌟 The Rime Voice Innovation: "Interrupt Me"

In real interviews, candidates naturally clarify questions, ask for hints, or interrupt an overly complex prompt. Most voice bots break or talk over the user. 

This project solves this hard voice-engineering challenge:

1. **Full-Duplex Speech & VAD**: The candidate's microphone remains actively streaming even while Rime is speaking.
2. **Instant Barge-In Cutoff**: When speech or an interruption is detected, Rime's audio stream is halted in **$< 200\text{ ms}$**, and any in-flight synthesis request is immediately aborted via `AbortController`.
3. **Context-Aware Intent Recovery**:
   - *"Stop, explain that more simply"* $\rightarrow$ Translates technical questions into **ELI5 (Explain Like I'm 5)** analogies.
   - *"Can you repeat that?"* $\rightarrow$ Smoothly replays the question without awkward restarts.
   - *"I'm stuck, give me a hint"* $\rightarrow$ Offers scaffolded hints and clues.
   - *"Slow down"* $\rightarrow$ Adjusts speaking rate (`speed_alpha: 0.85`).
4. **Live Telemetry HUD (Hackathon Evidence)**:
   - Live **Barge-In Cutoff Latency (ms)** meter.
   - Live **Recovery TTFA (Time to First Audio)** timer.
   - Real-time audit log tracking interruption classifications and resolution success.
   - Spoken filler-word tracker (`um`, `uh`, `like`, `basically`).

---

## 🏗️ Architecture

```text
[Candidate Speaks] ──(Microphone)──> [Continuous Web Speech / VAD]
                                                │
                                  ┌─────────────┴─────────────┐
                                  ▼                           ▼
                         [Agent is Silent]           [Rime is Speaking!]
                                  │                           │
                                  │                 🛑 BARGE-IN DETECTED
                                  │                 1. Abort Audio (<150ms)
                                  │                 2. Cancel in-flight TTS
                                  │                 3. Log Cutoff Timestamp
                                  │                           │
                                  ▼                           ▼
                         [Process Response]          [Interruption Handler]
                                  │                 ("Explain simpler", etc.)
                                  │                           │
                                  └─────────────┬─────────────┘
                                                ▼
                                   [Generate Tailored Prompt]
                                                │
                                                ▼
                                     [Rime TTS API: Mistv2]
                                  (ultra-low latency synthesis)
                                                │
                                                ▼
                                       🔊 [Rime Speaks]
                                 (Telemetry logged on HUD)
```

---

## 🛠️ Tech Stack

- **Backend**: Python (Flask)
- **Voice & TTS**: [Rime AI API](https://rime.ai/) (`mistv2` / `mistv3`, speaker: `astra`, `marsh`)
- **Speech Input**: Web Speech API (Continuous Full-Duplex Speech Recognition & VAD)
- **Interruption Engine**: Client-side instant audio cancellation + AbortController + Server-side recovery classifier
- **Evaluation & NLP**: `TextBlob` (Sentiment/Confidence) + Custom Verbal Fluency & Filler-Word Counter
- **UI**: Modern Glassmorphic Dashboard with Canvas Audio Orb & Telemetry HUD

---

## 🚀 Quick Start

### 1. Clone & Install
```bash
git clone https://github.com/ridaafreen-er/AI_Interviewer.git
cd AI_Interviewer
pip install -r requirements.txt
```

### 2. Configure Rime API Key
Copy `.env.example` to `.env` and add your Rime API key:
```env
RIME_API_KEY=your_rime_api_key_here
RIME_SPEAKER=astra
RIME_MODEL_ID=mistv2
RIME_SPEED_ALPHA=1.0
```
*(Note: If `RIME_API_KEY` is not provided, the app automatically runs in **Simulation Mode** using local fallback chimes and client-side speech synthesis so the entire pipeline and interruption logic can be demonstrated offline!)*

### 3. Run the App
```bash
python app.py
```
Open **`http://localhost:8080`** in Google Chrome or Microsoft Edge.

---

## 📂 Project Structure

```text
AI_Interviewer/
├── app.py                     # Main Flask server + Voice API routes
├── rime_service.py            # Rime TTS client (Mist models, caching, fallback)
├── voice_agent.py             # Interruption classifier & recovery prompt engine
├── requirements.txt           # Flask, requests, python-dotenv, textblob
├── .env.example               # Environment variables template
├── static/
│   ├── style.css              # Glassmorphic layout, Voice Orb, Telemetry HUD
│   ├── voice_controller.js    # Duplex audio, VAD, Barge-In cutoff (<200ms)
│   └── audio_visualizer.js    # Glowing canvas orb reacting to speech states
└── templates/
    ├── index.html             # Voice Studio with Telemetry HUD & Interruption dock
    ├── quiz.html              # Technical quiz suite
    └── portfolio.html         # Portfolio intelligence scanner
```

---

## 🤝 Contributing
Contributions are welcome! Feel free to submit an issue or PR.

## 📄 License
MIT License. Created by [Rida Aafreen](https://github.com/ridaafreen-er).
