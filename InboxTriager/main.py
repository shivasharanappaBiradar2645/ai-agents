import json
import time

from imap_tools import MailBox,AND
import ollama
from pydantic import BaseModel,EmailStr,Field


class Credentials(BaseModel):
    username: EmailStr
    password: str


class Response(BaseModel):
    delete: bool = Field(description="tells if the mail should be deleted or not")
    summary: str = Field(description="short summary of the mail very short.")



def load_credentials(path='emails.json'):
    with open('emails.json') as file:
        data = json.load(file)

    list_credentials:list[Credentials] = []
    for i in data["emails"]:
        try:
            list_credentials.append(Credentials(**i))
        except Exception as e:
            print(e)

    return list_credentials

        


client = ollama.Client()

Prompt = f"""
You are an email deletion decision agent.

Set `delete=true` if the email is:
- A newsletter, marketing email, or product announcement, even from a service the user actively uses
- An automated "here's what's new" / "here's a tip" / course promo / webinar invite
- Any email whose PRIMARY purpose is to get the user to read more content, buy something, or engage with a feature — not to convey an account-critical fact

Set `delete=false` if the email is:
- Transactional (billing, receipts, security alerts, GST/tax notices, password/account changes)
- Directly actionable (a failure notice, an error, something broken)
- Personal correspondence

When a promotional email ALSO contains a small transactional detail (e.g. "by the way, here's a billing update" buried in a newsletter), classify based on the PRIMARY purpose of the email, not incidental mentions.

Return ONLY JSON matching this schema:
{Response.model_json_schema()}

Email:

"""


for i in load_credentials():
    with MailBox('imap.gmail.com').login(i.username,i.password,"[Gmail]/Spam") as mailbox:
        criteria = AND(seen=False)
        for msg in mailbox.fetch(criteria,limit=10,reverse=True):
            response = client.chat(model="qwen3.5.4bmy",
                                   messages=[{
                                       'role':'user',
                                       'content':Prompt+ f"FROM: {msg.from_} Subject: {msg.subject} Body:{msg.text}"
                                   }],
                                   format=Response.model_json_schema(),
                                   think=False)
            try:
                email_response = Response.model_validate_json(response.message.content)
                print(email_response)
                #if email_response.delete:
                    #mailbox.delete([msg.uid])

            except Exception as e:
                print("failed to validate json")

            time.sleep(2)

