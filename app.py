"""
app.py
-------
Gradio application entry point.
All logic lives in ui/ and services/ - this file only assembles the layout
and wires up event handlers.
"""

import gradio as gr

from ui.components import (
    chatbot, topic_input, search_btn, session_state,
    source_checkboxes, feedback_input,
    approve_btn, reject_btn,
)
from ui.handlers import handle_search, handle_approve, handle_reject

_HITL_OUTPUTS = [source_checkboxes, feedback_input, approve_btn, reject_btn]

with gr.Blocks(title="Research Source Agent") as demo:
    gr.Markdown(
        "# Research Source Agent\n"
        "Enter a topic, the agent searches the web, and you decide which sources to keep.\n"
        "You can also reject the results and ask the agent to search again with your feedback."
    )

    session_state
    chatbot

    with gr.Row():
        topic_input
        search_btn

    source_checkboxes
    feedback_input

    with gr.Row():
        approve_btn
        reject_btn

    _search_outputs = [
        chatbot, session_state, topic_input, search_btn,
        *_HITL_OUTPUTS,
    ]

    search_btn.click(
        fn=handle_search,
        inputs=[topic_input, session_state, chatbot],
        outputs=_search_outputs,
    )
    topic_input.submit(
        fn=handle_search,
        inputs=[topic_input, session_state, chatbot],
        outputs=_search_outputs,
    )

    approve_btn.click(
        fn=handle_approve,
        inputs=[source_checkboxes, session_state, chatbot],
        outputs=[chatbot, session_state, *_HITL_OUTPUTS],
    )

    reject_btn.click(
        fn=handle_reject,
        inputs=[feedback_input, session_state, chatbot],
        outputs=[chatbot, session_state, *_HITL_OUTPUTS],
    )


if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft())
