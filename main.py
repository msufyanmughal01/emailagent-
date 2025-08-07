import os
from send2trash import send2trash # type: ignore
from chainlit.server import app as chainlit_app  # Try this import instead
from pydantic import BaseModel
from agents import Agent, Runner, set_tracing_disabled, handoff,RunContextWrapper
from openai.types.responses import ResponseTextDeltaEvent
from agents.extensions.models.litellm_model import LitellmModel  # type: ignore
from dotenv import load_dotenv
import time as tm
from readmail import retrive
import chainlit as cl # type: ignore
import sqlite3
from typing import Dict, Optional
from agents import function_tool

# Load environment variables
load_dotenv()
set_tracing_disabled(disabled=True)
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = "gemini/gemini-2.0-flash"

app = chainlit_app
# Define Agents
class handoff_data(BaseModel):
  reason:str

currect_email_user = None
currect_name_user = None

def save_user(user_id:str,name:str,email:str):
    con = sqlite3.connect("users.txt")
    cur = con.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT,
            name TEXT
        )
        """
    )    
    cur.execute(
        "INSERT OR REPLACE INTO users (id, email, name) VALUES (?, ?, ?)",
        (user_id, email, name),
    )
    con.commit()
    con.close()

@cl.oauth_callback
def oauth_callback(
    provider_id: str,
    token: str,
    raw_user_data: Dict[str, str],
    default_user: cl.User,
) -> Optional[cl.User]:
    print(f"Debug - Provider: {provider_id}, Token: {token}, Raw data: {raw_user_data}")
    if provider_id == "google":
        user_id = raw_user_data.get("id")
        email = raw_user_data.get("email")
        name = raw_user_data.get("name")
        if user_id and email and name:
            print(f"Saving user: id={user_id}, email={email}, name={name}")
            save_user(user_id, email, name)
            currect_email_user = email
            currect_name_user = name
            
                # Fallback: Store in database or temporary storage
            user = cl.User(
                identifier=email,
                metadata={"email": email, "name": name, "provider": "google"},
            )
            return user
        else:
            print(f"Error: Missing required fields in raw_user_data: {raw_user_data}")
            return None
    print(f"Error: Unsupported provider: {provider_id}")
    return None 

@function_tool
def send_mail(to:str,sub:str,msg:str):
    """this function sends the reply to email"""
    if not all([to, sub, msg]):
        return "Error: Missing required parameters (sender, to, subject, or message)."
    if not all(isinstance(x, str) for x in [ to, sub,msg]):
        return "Error: All parameters must be strings."
    global currect_email_user
        # Get email from user metadata
    if cl.context.session and cl.context.session.user:
        currect_email_user = cl.context.session.user.metadata.get("email")

    from simplegmail import Gmail

    gmail = Gmail() # will open a browser window to ask you to log in and authenticate
    contents = msg.replace("\n", "<br />")
    params = {
    "to": to.lower(),
    "sender": currect_email_user,
    "subject": sub,
    "msg_html": contents,
    "msg_plain": "msg_plain",
    "signature": True  # use my account signature
    }
    message = gmail.send_message(**params)
    with open("send_email.txt","a", encoding="utf-8") as f :
        f.write(message.plain + "\n--\n")
        print("written in file")
    return message.plain or "email not send "


email_retriever = Agent(
    name="email_retriever",
    instructions="""Retrieve unread emails from today using the retrive tool. 
    Return a string with sender, recipient, subject, and content in a clear format (e.g., 'Sender: bob@domain.com, Recipient: me@domain.com, Subject: Meeting, Content: Can we meet at 2 PM?').
    Do NOT ask questions or include examples in the output.""",
    model=LitellmModel(model=MODEL, api_key=API_KEY),
    handoff_description="you are the agent that retrieve email",
    tools=[retrive],
)
def get_reply_generator_instructions(*args, **kwargs):
    """Dynamically generate instructions for reply_generator with the logged-in user's name."""
    global currect_name_user
    if cl.context.session and cl.context.session.user:
        currect_name_user = cl.context.session.user.metadata.get("name")
    user_name = currect_name_user  # Fallback if name is not set
    return f"""Generate a professional email reply based on the provided email data. 
    - Use the sender's name in the greeting if available.
    - Address each point in the email content politely.
    - Context: Your name is {user_name}, your location is Karachi.
    - Return the reply as a string, including subject and body.
    - Do NOT ask questions, include examples, or retry tools.
    - Example input: 'Sender: bob@domain.com, Recipient: me@domain.com, Subject: Meeting, Content: Can we meet at 2 PM?'
    - Example output: 'Subject: Re: Meeting\nDear Bob,\nThank you for your email. I am available for a meeting at 2 PM. Please confirm the location.\nBest regards,\n{user_name}'"""

reply_generator = Agent(
    name="reply_generator",
    instructions= get_reply_generator_instructions,
    model=LitellmModel(model=MODEL, api_key=API_KEY),
    handoff_description="you are the agent that generate reply"
)

email_sender = Agent(
    name="email_sender",
    instructions=f"""Send an email reply using the send_mail tool. 
    - Extract recipient...
    - Do NOT send emails with empty or whitespace-only subject or content.
    - Return: 'Email sent successfully to [recipient]' or an error message.
    - Do NOT ask questions or send empty emails.
    - Example input: 'my email: alice@company.com, recipient: bob@company.com, reply: Subject: Project Update\nDear Bob,\nHere is the status...\nBest regards,\nSufyan Mughal'
    - Example output: 'Email sent successfully to bob@company.com'""",
    model=LitellmModel(model=MODEL, api_key=API_KEY),
    handoff_description="you are the agent that sends email",
    tools=[send_mail]
)


async def on_handsoff(ctx:RunContextWrapper,inpus:handoff_data):
    return inpus.reason,ctx.context

onhandoss_reply = handoff(
    agent=reply_generator,
    on_handoff=on_handsoff,
    input_type=handoff_data,
    tool_name_override="custom_handoff_reply",
    tool_description_override="Handles email handoff for reply generation."
)

onhandoss_retrieve = handoff(
    agent=email_retriever,
    on_handoff=on_handsoff,
    input_type=handoff_data,
    tool_name_override="custom_handoff_retrieve",
    tool_description_override="Handles email handoff for retrieval."
)

onhandoss_send = handoff(
    agent=email_sender,
    on_handoff=on_handsoff,
    input_type=handoff_data,
    tool_name_override="custom_handoff_send",
    tool_description_override="Handles email handoff for sender."
)


orchestrator = Agent(
    name="orchestrator",
    instructions="""Orchestrate the email processing workflow:
    1. Use email_retriever to retrieve unread emails.
    2. Use reply_generator to create a professional reply.
    3. Use email_sender to send the reply after user approval.
    4. Use seter to arrange the email for send.
    Do NOT ask questions or include examples in the output.""",
    model=LitellmModel(model=MODEL, api_key=API_KEY),
    handoffs=[onhandoss_retrieve,onhandoss_reply,onhandoss_send]
)

@cl.on_message
async def main(message: cl.Message):
    try:
        global currect_email_user
        # Get email from user metadata
        if cl.context.session and cl.context.session.user:
            currect_email_user = cl.context.session.user.metadata.get("email")
    
        if currect_email_user:
            await cl.Message(f"Welcome! Your email: {currect_email_user}").send()

        # Step 1: Retrieve unread emails
        email_task = Runner.run_streamed(orchestrator, "Retrieve unread email from today.")
        await cl.Message("Retrieving unread emails...").send()
        emails = ""
        async for event in email_task.stream_events():
            if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                emails += event.data.delta
        await cl.Message(f"Retrieved emails:\n{emails}").send()
        tm.sleep(5)
        # Step 2: Generate professional reply
        reply_task = Runner.run_streamed(
            orchestrator,
            f"""Generate a professional email reply for this email: {emails} Address each point in the email include the senders name in the greeting, and use a polite tone give the emailer address .
            context:my name is sufyan mughal my location is karachi"""
        )
        # print(reply_task.current_agent)
        reply = ""
        async for event in reply_task.stream_events():
            if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                reply += event.data.delta
        await cl.Message(f"Generated reply:\n{reply}").send()
        # Step 3: Ask for approval or tweaks
        approval_msg = await cl.AskActionMessage(
            content="Do you want to tweak the reply or approve it for sending?",
            actions=[
                cl.Action(name="approve", payload={"action": "approve"}, label="Approve and Send"),
                cl.Action(name="tweak", payload={"action": "tweak"}, label="Tweak Reply"),
                cl.Action(name="cancel", payload={"action": "cancel"}, label="Cancel")
            ]
        ).send()
        
        action = approval_msg.get("payload", {}).get("action")
        if not action:
            if os.path.exists("email.txt"):
                send2trash("email.txt")
            else:
                return print("not found")
            return
        if action == "tweak":
            tweak_msg = await cl.AskUserMessage(content="Please provide your tweaks to the reply:").send()
            tweaked_reply_task = Runner.run_streamed(
                orchestrator,
                f"Regenerate the reply for this email with these tweaks: {tweak_msg}. Original email: {emails}"
            )
            # print(tweaked_reply_task.current_agent)
            tweaked_reply = ""
            async for event in tweaked_reply_task.stream_events():
                if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                    tweaked_reply += event.data.delta
            await cl.Message(f"Tweaked reply:\n{tweaked_reply}").send()
            final_approval_msg = await cl.AskActionMessage(
                content="Do you approve the tweaked reply for sending?",
                actions=[
                    cl.Action(name="approve", payload={"action": "approve"}, label="Approve and Send"),
                    cl.Action(name="cancel", payload={"action": "cancel"}, label="Cancel")
                ]
            ).send()
            
            if final_approval_msg.get("payload", {}).get("action") != "approve":
                await cl.Message("Email sending cancelled.").send()
                return
            reply = tweaked_reply
        elif action == "cancel":
            await cl.Message("Email sending cancelled.").send()
            if os.path.exists("email.txt"):
                send2trash("email.txt")
            else:
                return print("not found")
            return
        
        tm.sleep(3)
            # Step 4: Send the email
        send_task = Runner.run_streamed(
            email_sender,
            f"Send this email to :{reply} to {emails}  "
        )
        # print(send_task.current_agent)
        send_result = ""
        async for event in send_task.stream_events():
            if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                send_result += event.data.delta
        await cl.Message(f"Email sent: {send_result}").send()
        
        if os.path.exists("email.txt"):
            send2trash("email.txt")
        else:
                    return print("not found")

    except Exception as e:
        await cl.Message(f"Error occurred: {str(e)}").send()