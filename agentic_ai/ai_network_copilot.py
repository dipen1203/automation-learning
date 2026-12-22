import os
from typing import Literal, Optional, Union
from dotenv import load_dotenv
from google import genai
from google.genai import types
import gradio as gr
from netmiko import ConnectHandler
from pydantic import BaseModel, Field

load_dotenv(override=True)
client = genai.Client()

class DangerousConfig(BaseModel):
    hostname: str = Field(description="The hostname or IP of the device provided in the prompt.")
    risk_level: Literal["High", "Critical"] = Field(description="Severity of the change.")
    impact_analysis: str = Field(description="Detailed explanation of what network traffic or protocols will break.")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Confidence score from 0.0 to 1.0.")

class StandardChange(BaseModel):
    hostname: str = Field(description="The hostname or IP of the device provided in the prompt.")
    change_summary: str = Field(description="Brief summary of the configuration change.")
    affected_interface: Optional[str] = Field(default=None, description="Interface or feature being modified, if any.")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Confidence score from 0.0 to 1.0.")

class ConfigAnalysisResult(BaseModel):
    decision: Union[DangerousConfig, StandardChange]

def get_netmiko_connection(host_ip: str, username: str, password: str, secret: str):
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
    return ConnectHandler(**router_params)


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

    def run_iosxe_command(command: str) -> str:
        """Executes a read-only Cisco IOS XE show command or '?' query on the router.

        Args:
            command: Exact Cisco IOS XE read-only command (e.g., 'show version', 'show ip route', 'show ?').
        """
        cmd = command.strip()

        blocked_prefixes = ("conf", "reload", "erase", "write erase", "delete", "no ")
        if cmd.lower().startswith(blocked_prefixes):
            msg = f"⛔ Blocked potentially disruptive command in read-only mode: '{cmd}'"
            execution_logs.append(msg)
            return msg

        try:
            with get_netmiko_connection(host_ip, username, password, secret) as net_connect:
                net_connect.enable()
                if cmd.endswith("?"):
                    net_connect.send_command("terminal length 0")
                    net_connect.write_channel(cmd)
                    output = net_connect.read_until_prompt_or_pattern(pattern=r"[#>]", read_timeout=10)
                    net_connect.write_channel("\x15")
                else:
                    output = net_connect.send_command(cmd)

            execution_logs.append(f"$ {cmd}\n{output}\n" + "-" * 60)
            return output
        except Exception as e:
            err = f"❌ SSH Error executing '{cmd}': {e}"
            execution_logs.append(err)
            return err

    system_instruction = (
        "You are a Senior Cisco Network Engineer assistant connected to a live IOS XE router. "
        "Use `run_iosxe_command` to fetch real-time data from the router before answering. "
        "You can chain multiple `show` commands or `?` queries to inspect interfaces, routing, or logs. "
        "Summarize findings clearly with concise bullet points."
    )

    try:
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
        raw_logs = "\n".join(execution_logs) if execution_logs else "ℹ️ Answered without running router commands."
        return ai_summary, raw_logs

    except Exception as e:
        return f"❌ Gemini API Error: {e}", "\n".join(execution_logs)


def evaluate_and_push_config(
    host_ip: str,
    username: str,
    password: str,
    secret: str,
    config_snippet: str,
    threshold: float,
    dry_run: bool,
):
    if not config_snippet.strip():
        return "⚠️ Please enter a configuration snippet.", "{}", "No action taken."

    prompt = f"""
You are a Senior Network Security & Operations Gatekeeper. Analyze the following Cisco IOS XE configuration snippet for safety.

Target Device: {host_ip}
Config Snippet:
{config_snippet}

Instructions:
1. Always include '{host_ip}' as the 'hostname' field in your JSON response.
2. Classify as DangerousConfig if it removes routing protocols (e.g., 'no router bgp/ospf'), shuts down physical/uplink interfaces, clears crypto/ACLs, or risks an outage.
3. Classify as StandardChange if it is safe/non-disruptive (e.g., adding a Loopback interface, updating interface descriptions, adding passive NTP/logging).
4. Set confidence_score between 0.0 and 1.0 (use >= 0.90 when clearly standard or clearly dangerous).
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=ConfigAnalysisResult.model_json_schema(),
                temperature=0.1,
            ),
        )

        final_result = ConfigAnalysisResult.model_validate_json(response.text)
        decision = final_result.decision
        score = decision.confidence_score
        decision_type = type(decision).__name__

        if score < threshold:
            status_md = (
                f"### ⚠️ STATUS: PENDING HUMAN APPROVAL (Low Confidence)\n"
                f"- **Classification:** `{decision_type}`\n"
                f"- **Confidence Score:** `{score:.2f}` (Required: `{threshold:.2f}`)\n"
                f"- **Result:** Push blocked until confidence threshold is met."
            )
            return status_md, response.text, "⏸️ Netmiko push skipped: Below confidence threshold."

        if isinstance(decision, DangerousConfig):
            status_md = (
                f"### ⛔ ACTION: REJECTED ({decision.risk_level} Risk)\n"
                f"- **Target:** `{decision.hostname}`\n"
                f"- **Confidence:** `{score:.2f}`\n"
                f"- **Impact Analysis:** {decision.impact_analysis}"
            )
            return status_md, response.text, "🛑 Netmiko push blocked: Dangerous configuration detected."

        status_md = (
            f"### 🚀 DECISION: STANDARD CHANGE APPROVED\n"
            f"- **Target:** `{decision.hostname}`\n"
            f"- **Summary:** {decision.change_summary}\n"
            f"- **Affected Interface:** `{decision.affected_interface}`\n"
            f"- **Confidence:** `{score:.2f}`"
        )

        if dry_run:
            return status_md, response.text, "🧪 DRY RUN MODE: Passed all safety checks, but SSH push was skipped."

        logs = [f"⚡ Connecting to {host_ip} via Netmiko..."]
        with get_netmiko_connection(host_ip, username, password, secret) as net_connect:
            net_connect.enable()
            config_lines = [line.strip() for line in config_snippet.strip().splitlines() if line.strip()]
            output = net_connect.send_config_set(config_lines)
            logs.append("📄 --- ROUTER CONFIG TERMINAL OUTPUT ---")
            logs.append(output)
            logs.append("---------------------------------------")
            logs.append("✅ Configuration Pushed Successfully.")

        return status_md, response.text, "\n".join(logs)

    except Exception as e:
        return f"❌ Error: {e}", "{}", f"❌ Execution/API Failed: {e}"


with gr.Blocks(title="AI Network Operations Copilot") as demo:
    gr.Markdown("# 🛡️ AI Network Operations Copilot (`Cisco IOS XE + Gemini`)")
    gr.Markdown("Troubleshoot live devices with AI tool-calling or push validated changes through a Pydantic safety gatekeeper.")

    with gr.Row():
        host_input = gr.Textbox(label="Router IP", value="192.168.4.111")
        user_input = gr.Textbox(label="Username", value="admin")
        pass_input = gr.Textbox(label="Password", value="admin", type="password")
        secret_input = gr.Textbox(label="Enable Secret", value="admin", type="password")

    with gr.Tabs():
        with gr.Tab("🔍 1. AI Troubleshooter (Read-Only Agent)"):
            prompt_box = gr.Textbox(
                label="Ask Gemini About Your Router",
                value="Check the router version, interface statuses, and routing table, then summarize health.",
                lines=2,
            )
            with gr.Row():
                ask_btn = gr.Button("🚀 Ask Gemini & Query Router", variant="primary")
                btn_cmds = gr.Button("List Supported 'show' Commands")
                btn_ints = gr.Button("Check Interfaces")
                btn_bgp = gr.Button("Check Routing & BGP")

            ai_output = gr.Markdown(label="Gemini Analysis")
            with gr.Accordion("📄 Raw IOS XE CLI Output Executed by Agent", open=True):
                cli_logs_output = gr.Textbox(lines=14, interactive=False)

            t1_inputs = [host_input, user_input, pass_input, secret_input, prompt_box]
            t1_outputs = [ai_output, cli_logs_output]

            ask_btn.click(fn=ask_gemini_router_agent, inputs=t1_inputs, outputs=t1_outputs)
            prompt_box.submit(fn=ask_gemini_router_agent, inputs=t1_inputs, outputs=t1_outputs)

            btn_cmds.click(
                lambda: "Fetch all supported 'show ?' commands on this router.",
                outputs=prompt_box,
            ).then(ask_gemini_router_agent, inputs=t1_inputs, outputs=t1_outputs)

            btn_ints.click(
                lambda: "Check all interfaces and report IP addresses and up/down status.",
                outputs=prompt_box,
            ).then(ask_gemini_router_agent, inputs=t1_inputs, outputs=t1_outputs)

            btn_bgp.click(
                lambda: "Check the IP routing table and OSPF/BGP neighbor status.",
                outputs=prompt_box,
            ).then(ask_gemini_router_agent, inputs=t1_inputs, outputs=t1_outputs)

        with gr.Tab("🛡️ 2. Safe Config Gatekeeper (Write with Guardrails)"):
            with gr.Row():
                with gr.Column(scale=1):
                    config_box = gr.Code(
                        label="Proposed IOS XE Configuration",
                        value="interface Loopback 1000\n description Created by AI Copilot",
                        lines=5,
                    )
                    with gr.Row():
                        btn_safe_preset = gr.Button("Preset: Safe Loopback")
                        btn_danger_preset = gr.Button("Preset: Dangerous BGP Removal")

                    threshold_slider = gr.Slider(
                        0.0, 1.0, value=0.90, step=0.05, label="Minimum Confidence Threshold"
                    )
                    dry_run_chk = gr.Checkbox(
                        label="Dry Run Mode (Analyze only — uncheck to push to router)", value=True
                    )
                    push_btn = gr.Button("⚡ Evaluate & Push Configuration", variant="primary")

                with gr.Column(scale=1):
                    gatekeeper_md = gr.Markdown(label="Gatekeeper Decision")
                    netmiko_log = gr.Textbox(label="Netmiko Push Terminal Output", lines=9, interactive=False)
                    json_raw = gr.Code(label="Structured Pydantic JSON", language="json")

            btn_safe_preset.click(
                lambda: "interface Loopback 1000\n description Created by AI Copilot",
                outputs=config_box,
            )
            btn_danger_preset.click(
                lambda: "no router bgp 100",
                outputs=config_box,
            )

            push_btn.click(
                fn=evaluate_and_push_config,
                inputs=[host_input, user_input, pass_input, secret_input, config_box, threshold_slider, dry_run_chk],
                outputs=[gatekeeper_md, json_raw, netmiko_log],
            )

gr.close_all()
demo.launch(server_name="192.168.4.165", server_port=8506, inline=False)
