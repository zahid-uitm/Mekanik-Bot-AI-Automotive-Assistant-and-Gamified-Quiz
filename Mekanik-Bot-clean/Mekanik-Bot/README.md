# Mekanik Bot: AI Automotive Assistant and Gamified Quiz

A Flask web app that helps car owners understand vehicle problems in plain language, with a gamified diagnostic quiz. Built as a university assignment (CSC649).

## Features
- **AI chatbot** using OpenAI `gpt-4o-mini` with a localised Malaysian "pomen" (mechanic) persona.
- **Car profile** (model and mileage) so advice is tailored to the vehicle.
- **Safety guardrail:** for brake, steering or serious leak issues the bot tells users to visit a workshop and not to drive an unsafe car.
- **Context memory:** keeps the last 6 messages so the conversation stays coherent.
- **Gamified quiz:** 4-option diagnostic scenarios across 11 vehicle systems, with points (+10 per chat, +20 per correct answer) and 4 mechanic ranks, stored in SQLite.
- **REST endpoints:** `/chat`, `/generate_quiz`, `/quiz_answer`, `/clear`.

## Tech stack
Python, Flask, Flask-SQLAlchemy (SQLite), OpenAI API, HTML/CSS/JavaScript.

## Run locally
```bash
pip install -r requirements.txt
cp Mekanik_Bot/app.env.example Mekanik_Bot/app.env   # then add your OpenAI API key
python Mekanik_Bot/MekanikBot.py
```
Open http://127.0.0.1:5000 in your browser.

> Never commit `app.env`: it holds your API key and is listed in `.gitignore`.
