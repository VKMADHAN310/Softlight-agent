import asyncio
import os
import re
import json
import time
import base64
from pathlib import Path
from dotenv import load_dotenv

from browser_use.agent.views import AgentOutput
from browser_use import Agent, Browser, ChatGoogle

load_dotenv()

# --- Configuration ---
LLM_MODEL = "gemini-2.5-flash"
HEADLESS_MODE = False

# --- Helper Functions ---
def slugify(text: str) -> str:
    text = re.sub(r'[^\w\s-]', '', text.lower())
    return re.sub(r'[\s_-]+', '-', text).strip('-_')

def ensure_env_keys():
    if not os.getenv("GOOGLE_API_KEY") and os.getenv("GEMINI"):
        os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI"]

def base64_to_image(base64_string: str, output_filename: str):
    if "," in base64_string:
        base64_string = base64_string.split(",")[1]
    
    try:
        img_data = base64.b64decode(base64_string)
        with open(output_filename, "wb") as f:
            f.write(img_data)
        return output_filename
    except Exception as e:
        print(f"Error decoding base64: {e}")
        return None

# --- Dataset Writer ---
class DatasetWriter:
    
    def __init__(self, task_name: str):
        self.task_name = task_name
        self.safe_task_name = slugify(task_name)
        session_time = time.strftime("%Y%m%d-%H%M%S")
        self.session_dir = Path("artifacts") / self.safe_task_name / session_time
        self.screenshots_dir = self.session_dir / "screenshots"
        
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.session_dir / "steps.jsonl"
        
        self.screenshot_counter = 0
        
        print(f"🗂️  Saving dataset to: {self.session_dir}")

    def save_blurb(self, start_url: str, prompt: str):
        blurb_content = (
            f"Task: {self.task_name}\n"
            f"Start URL: {start_url}\n"
            f"Prompt: {prompt}\n"
        )
        (self.session_dir / "blurb.txt").write_text(blurb_content)

    def save_step_metadata(self, state, model_output: AgentOutput, steps: int):
        """Save step metadata to steps.jsonl"""
        try:
            # Extract thoughts from the model output
            thoughts = {
                "page_summary": getattr(model_output.current_state, 'page_summary', None),
                "evaluation": getattr(model_output.current_state, 'evaluation_previous_goal', None),
                "memory": getattr(model_output.current_state, 'memory', None),
                "next_goal": getattr(model_output.current_state, 'next_goal', None),
            }
            
            # Extract actions
            actions = [action.model_dump(exclude_unset=True) for action in model_output.action]
            
            # Build step data
            step_data = {
                "step": steps,
                "url": state.url,
                "thoughts": thoughts,
                "actions": actions,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            }
            
            # Write to JSONL file
            with open(self.log_file, "a") as f:
                f.write(json.dumps(step_data) + "\n")
            
            print(f"  ... 📝 Logged step {steps} metadata")
                
        except Exception as e:
            print(f"[Metadata Error] Step {steps}: {e}")

    async def capture_screenshot(self, browser_session, description=""):
        """Capture screenshot with simple sequential numbering"""
        try:
            self.screenshot_counter += 1
            
            # Get CDP session from browser_session
            cdp_session = await browser_session.get_or_create_cdp_session()
            
            # Take screenshot using CDP Page.captureScreenshot
            result = await cdp_session.cdp_client.send.Page.captureScreenshot(
                params={'format': 'png'},
                session_id=cdp_session.session_id
            )
            
            screenshot_base64 = result['data']
            
            # Simple sequential numbering
            filename = f"{self.screenshot_counter:03d}.png"
            
            output_path = self.screenshots_dir / filename
            base64_to_image(screenshot_base64, str(output_path))
            
            print(f"  ... 📸 Screenshot {filename}: {description}")
            
        except Exception as e:
            print(f"[Screenshot Error]: {e}")

    async def capture_before_action(self, browser_session, action_type):
        """Capture screenshot BEFORE action with detection box visible"""
        await self.capture_screenshot(browser_session, f"BEFORE {action_type}")

    async def capture_after_action(self, browser_session, action_type):
        """Capture screenshot AFTER action (page loaded)"""
        # Wait a moment for page to fully load
        await asyncio.sleep(2)
        await self.capture_screenshot(browser_session, f"AFTER {action_type}")


# Global writer
_global_writer = None


def patch_action_watchdog():
    """Patch the library's action watchdog at the source"""
    
    from browser_use.browser.watchdogs.default_action_watchdog import DefaultActionWatchdog
    
    # Check if already patched by looking for a marker attribute
    if hasattr(DefaultActionWatchdog.on_ClickElementEvent, '_screenshot_patched'):
        print("✅ Action watchdog already patched, skipping")
        return
    
    # Save original methods BEFORE any patching
    _original_on_click = DefaultActionWatchdog.on_ClickElementEvent
    _original_on_type = DefaultActionWatchdog.on_TypeTextEvent
    
    async def on_ClickElementEvent(self, event):
        """Intercept BEFORE and AFTER click"""
        global _global_writer
        
        if _global_writer:
            # BEFORE screenshot
            await _global_writer.capture_before_action(self.browser_session, "click")
        
        # Execute the ORIGINAL click
        result = await _original_on_click(self, event)
        
        if _global_writer:
            # AFTER screenshot (for navigation clicks)
            await _global_writer.capture_after_action(self.browser_session, "click")
        
        return result
    
    async def on_TypeTextEvent(self, event):
        """Intercept BEFORE typing"""
        global _global_writer
        
        if _global_writer:
            # BEFORE screenshot
            await _global_writer.capture_before_action(self.browser_session, "input")
        
        # Execute the ORIGINAL typing
        result = await _original_on_type(self, event)
        
        # No need for AFTER screenshot for typing
        
        return result
    
    # Mark as patched BEFORE replacing
    on_ClickElementEvent._screenshot_patched = True
    on_TypeTextEvent._screenshot_patched = True
    
    # Replace the methods globally
    DefaultActionWatchdog.on_ClickElementEvent = on_ClickElementEvent
    DefaultActionWatchdog.on_TypeTextEvent = on_TypeTextEvent
    
    print("✅ Patched action watchdog functions")


# --- The Interactive Capture System ---
async def run_interactive_task(task_name: str, start_url: str, prompt: str):
    print(f"--- 🚀 Starting task: {task_name} ---")
    
    global _global_writer
    writer = DatasetWriter(task_name)
    _global_writer = writer
    
    writer.save_blurb(start_url, prompt)
    
    # Step callback to log metadata
    def step_callback(state, model_output: AgentOutput, steps: int):
        print(f"  ... 📊 Step {steps} completed")
        writer.save_step_metadata(state, model_output, steps)
    
    browser = None
    try:
        # PATCH THE LIBRARY FUNCTIONS FIRST (only once globally)
        patch_action_watchdog()
        
        browser = Browser(
            headless=HEADLESS_MODE,
            keep_alive=True,
            minimum_wait_page_load_time=3.0,
            wait_for_network_idle_page_load_time=3.0, 
            wait_between_actions=3.0 
        )
        await browser.start()
        
        print(f"\n--- 🔴 USER ACTION REQUIRED 🔴 ---")
        print(f"Opening browser to: {start_url}")
        
        page = await browser.new_page(start_url)
        
        print("Please log in or set up the page as needed.")
        print("IMPORTANT: Make sure the page is FULLY LOADED before pressing Enter!")
        input("✅ Press Enter in this terminal when you are ready for the agent...")
        
        ensure_env_keys() 
        llm = ChatGoogle(model=LLM_MODEL)
        
        agent_prompt = f"You are already logged in. Your task is: {prompt}"
        
        agent = Agent(
            task=agent_prompt,
            llm=llm,
            browser=browser,
            register_new_step_callback=step_callback  # Register step callback
        )
        
        # Capture INITIAL screenshot before agent starts
        if browser and hasattr(browser, 'session') and browser.session:
            await writer.capture_screenshot(browser.session, "Initial state")
        
        print(f"🤖 Agent starting prompt: '{agent_prompt}'")
        result = await agent.run()
        
        # Capture FINAL screenshot after agent completes
        if browser and hasattr(browser, 'session') and browser.session:
            await writer.capture_screenshot(browser.session, "Final state")
        
        print(f"\n✅ Task completed: {task_name}")

        if result and result.history:
            last_result = result.history[-1].result[-1]
            print(f"📝 Agent's final response: {last_result.extracted_content}")
        else:
            print("📝 Agent finished, but no final summary was found.")

    except Exception as e:
        print(f"\n❌ Task failed: {task_name}")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        if browser:
            await browser.stop()
        print(f"--- ✅ Finished task: {task_name} ---")
        print(f"Your full dataset is saved in: {writer.session_dir}")


async def main():
    print("--- 🤖 AI Agent Task Runner (Real-time Capture) ---")
    print("Enter 'exit' or 'quit' at any prompt to stop.")
    
    while True:
        task_name = input("\nWhat is the name of this task? (e.g., 'Linear Create Project'): \n")
        if task_name.lower() in ['exit', 'quit']: break
            
        start_url = input("What is the URL to start at? (e.g., 'https://linear.app/login'): \n")
        if start_url.lower() in ['exit', 'quit']: break
            
        prompt = input("What is the task for the agent? (e.g., 'Create a new project named Foo'): \n")
        if prompt.lower() in ['exit', 'quit']: break

        if not all([task_name, start_url, prompt]):
            print("All fields are required. Please try again.")
            continue
            
        await run_interactive_task(task_name, start_url, prompt)
        
    print("Exiting...")

if __name__ == "__main__":
    asyncio.run(main())