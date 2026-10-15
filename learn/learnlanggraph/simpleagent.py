from langchain_ollama import ChatOllama
from langchain_core.tools import tool
from langgraph.graph import StateGraph,MessagesState,START
from langgraph.prebuilt import ToolNode, tools_condition


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers"""
    return a * b


@tool
def get_word_length(word: str) -> int:
    """Return the number of characters in a word"""
    return len(word)

tools = [multiply,get_word_length]
llm = ChatOllama(model="gemmamy",temperature=0).bind_tools(tools)

def call_model(state: MessagesState):
    return {"messages": [llm.invoke(state["messages"])]}


builder = StateGraph(MessagesState)
builder.add_node("model",call_model)
builder.add_node("tools",ToolNode(tools))

builder.add_edge(START,"model")
builder.add_conditional_edges("model",tools_condition)
builder.add_edge("tools","model")

agent = builder.compile()

result = agent.invoke({
    "messages":[("user","What is 68*26 and how long is the name 'shivasharanappa'? than multiple the answer of the length of the string with the answer")]
})

for m in result["messages"]:
    m.pretty_print()