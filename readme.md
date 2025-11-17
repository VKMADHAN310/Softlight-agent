# AI Agent Screenshot Capture System

A Python tool that uses AI to automatically navigate web apps and capture screenshots of each step in a workflow. Perfect for creating visual documentation or training datasets.

## What It Does

This tool lets an AI agent automatically:
1. Navigate through web applications
2. Click buttons, fill forms, and interact with the UI
3. Capture screenshots **before** and **after** each action
4. Save everything in an organized folder structure

The key feature: it captures UI states that don't have URLs (like modals, dropdowns, and forms).

## Installation

1. **Install Python 3.12+**

2. **Clone/Download this project**

3. **Install dependencies:**
```bash
pip install browser-use google-generativeai python-dotenv
```

4. **Get a Google API key:**
   - Go to https://aistudio.google.com/app/apikey
   - Create a new API key
   - Copy it

5. **Create a `.env` file in the project folder:**
```bash
GOOGLE_API_KEY=your_api_key_here
```

## How to Run
```bash
python main.py
```

The program will ask you three questions:
1. **Task name** - A name for this task (e.g., "Linear Create Project")
2. **Start URL** - Where to begin (e.g., "https://linear.app/login")
3. **Task description** - What you want the AI to do (e.g., "Create a new project")

## Example: Creating a Project in Linear

Here's a complete example:

### 1. Start the program
```bash
python main.py
```

### 2. Answer the prompts
```
What is the name of this task? 
> linear create project

What is the URL to start at?
> https://linear.app/login

What is the task for the agent?
> create a new project named Test Project
```

### 3. Log in manually
- The browser will open to Linear's login page
- Log in with your credentials
- Navigate to your workspace
- **Wait for the page to fully load**
- Press Enter in the terminal

### 4. Watch the AI work
The agent will:
1. Navigate to the Projects page
2. Click "Add Project"
3. Fill in the project name
4. Click "Create Project"

### 5. Check the results
Find your screenshots in:
```
artifacts/linear-create-project/20251116-123456/screenshots/
├── 001.png  # Initial state (Projects page)
├── 002.png  # Before clicking "Add Project" (with orange detection box)
├── 003.png  # After clicking (modal opened)
├── 004.png  # Before typing project name (with orange detection box)
├── 005.png  # Before clicking "Create Project" (with orange detection box)
├── 006.png  # After clicking (project created)
├── 007.png  # Final state
```

You'll also get:
- `blurb.txt` - Description of the task
- `steps.jsonl` - Detailed metadata about each step

## Output Structure
```
artifacts/
└── {task-name}/
    └── {timestamp}/
        ├── blurb.txt           # Task description
        ├── steps.jsonl         # Step-by-step metadata
        └── screenshots/
            ├── 001.png         # Initial state
            ├── 002.png         # Before action 1
            ├── 003.png         # After action 1
            ├── 004.png         # Before action 2
            └── ...
```

### What's in blurb.txt
```
Task: linear create project
Start URL: https://linear.app/login
Prompt: create a new project named Test Project
```

### What's in steps.jsonl
Each line contains metadata about a step:
```json
{
  "step": 2,
  "url": "https://linear.app/projects",
  "thoughts": {
    "evaluation": "Successfully navigated to projects page",
    "next_goal": "Click the Add Project button"
  },
  "actions": [{"click": {"index": 5289}}],
  "timestamp": "2025-11-16 12:34:56"
}
```

## Key Features

### 🎯 Before/After Screenshots
Every action gets TWO screenshots:
- **BEFORE**: Shows what the agent sees (with orange detection boxes)
- **AFTER**: Shows the result (modal opened, page changed, etc.)

### 📝 Sequential Numbering
Screenshots are numbered sequentially: `001.png`, `002.png`, `003.png`...

### 🤖 AI-Driven
The agent decides what to click and when - no hardcoded workflows.

### 📊 Rich Metadata
`steps.jsonl` contains the agent's reasoning at each step.


## How It Works

1. **Patches browser-use library** - Intercepts click and input actions
2. **Captures screenshots** - Uses Chrome DevTools Protocol
3. **Before action** - Takes screenshot showing detection boxes
4. **After action** - Waits 2 seconds, takes screenshot showing result
5. **Saves everything** - Organized by task and timestamp

## Requirements

- Python 3.12+
- Chrome browser
- Google API key (Gemini)
- Internet connection

## Credits

Built using:
- [browser-use](https://github.com/browser-use/browser-use) - AI browser automation
- [Google Gemini 2.5 Flash](https://ai.google.dev/) - Vision and reasoning

---

