"""
ui/components.py
─────────────────
Defines all Gradio UI components as module-level objects
so they can be shared between layout and event handlers.
"""

import gradio as gr

chatbot = gr.Chatbot(label="Conversation", height=500)

topic_input = gr.Textbox(
    placeholder="e.g. Artificial Intelligence in healthcare",
    label="Research Topic",
    scale=5,
)

search_btn = gr.Button("🔍 Search", variant="primary", scale=1)

source_checkboxes = gr.CheckboxGroup(
    label="📋 Select sources to keep (uncheck any you want to remove)",
    visible=False,
    interactive=True,
)

feedback_input = gr.Textbox(
    placeholder="Explain what was wrong and what you need instead…",
    label="💬 Feedback for re-search",
    visible=False,
    lines=2,
)

approve_btn = gr.Button("✅ Approve Selected", variant="primary", visible=False)
reject_btn  = gr.Button("🔄 Reject & Re-search", variant="secondary", visible=False)

session_state = gr.State({})
