import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
import gradio as gr
from netmiko import ConnectHandler

load_dotenv(override=True)
client = genai.Client()


def ask_gemini_router_agent(
    host_ip: str,
    username: str,
    password: str,
    secret: str,
    user_prompt: str,
):
  if not user_prompt.strip():
    return "⚠️ Please enter a question or command.", "No commands executed."

  execution_logs = []

  # --- 1. Define the Netmiko Tool that Gemini Can Call ---
  def run_iosxe_command(command: str) -> str:
    """Executes a read-only Cisco IOS XE show command on the router and returns the CLI output.

    Args:
        command: The exact Cisco IOS XE command to run (e.g., 'show version',
          'show ip interface brief', 'show ?').
    """
    cmd = command.strip()

    # Safety guard: block configuration or destructive commands
    blocked_prefixes = ("conf", "reload", "erase", "write erase", "delete", "no ")
    if cmd.lower().startswith(blocked_prefixes):
      msg = f"⛔ Blocked potentially disruptive command: '{cmd}'"
      execution_logs.append(msg)
      return msg

    router_params = {
        "device_type": "cisco_xe",
        "host": host_ip.strip(),
        "username": username.strip(),
        "password": password,
        "secret": secret if secret.strip() else password,
        "use_keys": False,
        "allow_agent": False,
        "fast_cli": False,
        "conn_timeout": 15,
    }

    try:
      with ConnectHandler(**router_params) as net_connect:
        net_connect.enable()
        if cmd.endswith("?"):
          net_connect.send_command("terminal length 0")
          net_connect.write_channel(cmd)
          output = net_connect.read_until_prompt_or_pattern(
              pattern=r"[#>]", read_timeout=10
          )
          net_connect.write_channel("\x15")
        else:
          output = net_connect.send_command(cmd)

      execution_logs.append(f"$ {cmd}\n{output}\n" + "-" * 60)
      return output
    except Exception as e:
      err = f"❌ SSH Error executing '{cmd}': {e}"
      execution_logs.append(err)
      return err

  # --- 2. Let Gemini Decide Which Commands to Fetch & Analyze ---
  system_instruction = (
      "You are a Senior Cisco Network Engineer assistant connected to a live IOS XE router. "
      "Use the `run_iosxe_command` tool to fetch real-time data from the router whenever needed. "
      "You can run multiple `show` commands or `?` help queries to gather full details before answering. "
      "Summarize your findings clearly with bullet points."
  )

  try:
    # Automatic function calling runs the tool loop until Gemini has the final answer
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[run_iosxe_command],
            temperature=0.2,
        ),
    )

    ai_summary = response.text or "✅ Commands executed (see raw logs)."
    raw_logs = (
        "\n".join(execution_logs)
        if execution_logs
        else "ℹ️ Gemini answered directly without needing to run router commands."
    )
    return ai_summary, raw_logs

  except Exception as e:
    return f"❌ Gemini API Error: {e}", "\n".join(execution_logs)


# --- 3. Build Browser Interface ---
with gr.Blocks(title="Gemini AI IOS XE Router Agent") as demo:
  gr.Markdown("# 🤖 Google AI Studio (Gemini) + Cisco IOS XE Live Agent")
  gr.Markdown(
      "Ask questions in plain English or request specific commands—Gemini will automatically query `192.168.4.111` via Netmiko."
  )

  with gr.Row():
    host_input = gr.Textbox(label="Router IP", value="192.168.4.111")
    user_input = gr.Textbox(label="Username", value="admin")
    pass_input = gr.Textbox(label="Password", value="admin", type="password")
    secret_input = gr.Textbox(label="Enable Secret", value="admin", type="password")

  prompt_box = gr.Textbox(
      label="Ask Gemini Anything About Your Router",
      value="Check the router version, interface statuses, and routing table, then summarize the current health.",
      lines=2,
  )

  with gr.Row():
    ask_btn = gr.Button("🚀 Ask Gemini & Fetch Live Router Data", variant="primary")
    btn_cmds = gr.Button("Fetch All Supported 'show' Commands")
    btn_ints = gr.Button("Check Interface Statuses")
    btn_bgp = gr.Button("Check Routing & BGP")

  with gr.Row():
    ai_output = gr.Markdown(label="Gemini AI Analysis & Answer")

  with gr.Accordion("📄 Raw IOS XE CLI Commands & Output Executed by Gemini", open=True):
    cli_logs_output = gr.Textbox(lines=16, interactive=False)

  inputs = [host_input, user_input, pass_input, secret_input, prompt_box]
  outputs = [ai_output, cli_logs_output]

  ask_btn.click(fn=ask_gemini_router_agent, inputs=inputs, outputs=outputs)
  prompt_box.submit(fn=ask_gemini_router_agent, inputs=inputs, outputs=outputs)

  btn_cmds.click(
      lambda: "Fetch all supported 'show ?' commands on this router and group them by category.",
      outputs=prompt_box,
  ).then(ask_gemini_router_agent, inputs=inputs, outputs=outputs)

  btn_ints.click(
      lambda: "Check all interfaces on this router and tell me their IP addresses and up/down status.",
      outputs=prompt_box,
  ).then(ask_gemini_router_agent, inputs=inputs, outputs=outputs)

  btn_bgp.click(
      lambda: "Inspect the IP routing table and check if OSPF or BGP is configured.",
      outputs=prompt_box,
  ).then(ask_gemini_router_agent, inputs=inputs, outputs=outputs)

gr.close_all()
demo.launch(server_name="192.168.4.165", server_port=8506, inline=False)
