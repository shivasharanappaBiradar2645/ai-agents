from ollama import Client

client = Client()

response = client.chat(
    model="gemmamy",
    messages=[{
        "role": "user",
        "content": "What is in this image? Describe it in detail.",
        "images": ["/home/shiv/Downloads/jpeg/Untitled.jpeg"]  
    }]
)

print(response.message.content)