"""Analysis Agent Module (Flexible Version)

Purpose:
    Provide a flexible, *non‑deterministic* analysis pathway that delegates
    exploratory data summarization and visualization design to an Azure AI
    Foundry Agent with the Code Interpreter tool enabled.

Key Changes vs Previous (deterministic) Implementation:
    - Removed hard‑coded bar chart / step list instructions.
    - Added a planning oriented system prompt encouraging the agent to:
        1. Inspect JSON structure.
        2. Propose a concise visualization plan (max configurable).
        3. Execute code to generate one or more charts (PNG files) whose
           filenames are normalized.
        4. Output a short textual insight summary (NOT raw data dump).
    - Added environment variable controls:
        * ANALYSIS_AGENT_ENABLE (default: true)
        * ANALYSIS_AGENT_MAX_CHARTS (default: 6)
        * ANALYSIS_AGENT_REQUIRE_PLAN (default: true) – instruct agent to
          print a "PLAN:" section before executing code (helps traceability).
        * ANALYSIS_AGENT_MODEL_DEPLOYMENT – override model.
    - Added optional caller provided `instructions_override` for advanced use.
    - Supports multiple PNG outputs (downloads all discoverable charts).

Return Value:
    Currently returns the *first* downloaded PNG path for backward
    compatibility. Logs additional chart paths. (Could later evolve to
    return a list without breaking callers by adding a flag.)
"""
from __future__ import annotations

import os
import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
import logging

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from azure.ai.agents.models import (
    CodeInterpreterTool,
    FilePurpose,
    MessageAttachment,
)

logger = logging.getLogger(__name__)

# Use project root for results directory to ensure consistent file placement
PROJECT_ROOT = Path(__file__).parent.parent
RESULTS_DIR = PROJECT_ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)


async def _poll_run(client, thread_id: str, run_id: str, poll_interval: float = 2.0, timeout: float = 300.0):
    """Poll an agent run until completion or timeout."""
    import time
    start = time.time()
    while True:
        run = await client.runs.get(thread_id=thread_id, run_id=run_id)
        if run.status not in ["queued", "in_progress", "cancelling"]:
            return run
        if time.time() - start > timeout:
            raise TimeoutError("Analysis agent run timed out")
        await asyncio.sleep(poll_interval)


def _extract_file_ids_from_messages(messages) -> List[str]:
    """Attempt to extract generated file IDs from assistant messages.

    This is heuristic because SDK shapes may vary; we look for content blocks
    having a 'file_id' attribute or nested structures referencing files.
    """
    file_ids: List[str] = []
    try:
        for msg in messages:
            if getattr(msg, 'role', None) != 'assistant':
                continue
            for content in getattr(msg, 'content', []) or []:
                # Some SDK versions may expose code interpreter outputs differently
                if hasattr(content, 'file_id'):
                    file_ids.append(content.file_id)
                # Nested attributes (e.g., content.text / annotations) ignored here
                # Add more extraction logic if SDK surface differs
    except Exception as ex:  # defensive
        logger.debug(f"File ID extraction issue: {ex}")
    return list(dict.fromkeys(file_ids))  # dedupe preserving order


def _serialize_message(msg) -> Dict[str, Any]:
    """Best-effort serialization of a message for logging/export.

    We avoid assuming stable SDK internals; only capture safe attributes.
    """
    data: Dict[str, Any] = {
        "id": getattr(msg, 'id', None),
        "role": getattr(msg, 'role', None),
        "created_at": getattr(msg, 'created_at', None),
        "run_id": getattr(msg, 'run_id', None),
        "file_ids": [],
        "content": [],
    }
    raw_content = getattr(msg, 'content', []) or []
    for c in raw_content:
        block: Dict[str, Any] = {"type": getattr(c, 'type', None)}
        if hasattr(c, 'text'):
            # Some SDK shapes: c.text.value or c.text (string)
            text_val = getattr(c, 'text', None)
            if hasattr(text_val, 'value'):
                block['text'] = getattr(text_val, 'value', None)
            else:
                block['text'] = text_val
        if hasattr(c, 'file_id'):
            fid = getattr(c, 'file_id')
            block['file_id'] = fid
            data['file_ids'].append(fid)
        # Code interpreter outputs might expose 'image_file' or other nested members
        if hasattr(c, 'image_file'):
            img = getattr(c, 'image_file')
            img_id = getattr(img, 'file_id', None)
            block['image_file'] = {"file_id": img_id}
            if img_id:
                data['file_ids'].append(img_id)
        if hasattr(c, 'annotations'):
            ann_list = []
            for ann in getattr(c, 'annotations', []) or []:
                ann_list.append({
                    'type': getattr(ann, 'type', None),
                    'file_id': getattr(ann, 'file_id', None),
                    'text': getattr(ann, 'text', None)
                })
                fid2 = getattr(ann, 'file_id', None)
                if fid2:
                    data['file_ids'].append(fid2)
            block['annotations'] = ann_list
        data['content'].append(block)
    # dedupe file_ids while preserving order
    seen = set()
    dedup = []
    for fid in data['file_ids']:
        if fid and fid not in seen:
            seen.add(fid)
            dedup.append(fid)
    data['file_ids'] = dedup
    return data


def _build_flexible_instructions(max_charts: int, require_plan: bool) -> str:
    """Construct a flexible, non-deterministic instruction block for the agent.

    The agent is encouraged (not rigidly forced) to follow a plan → execute →
    summarize cycle, producing up to `max_charts` PNG visualizations.
    """
    plan_clause = (
        "FIRST output a short section starting with 'PLAN:' describing which visualizations you will create and why."
        if require_plan else ""
    )
    return (
        "You are an advanced data analysis agent. You are given 1 JSON file containing test harness performance "
        "results comparing multiple API patterns (e.g., Agents API, Assistants API, RAG variants). "
        f"{plan_clause} Then write Python code inside the code interpreter to:\n"
        " - Load the JSON (detect dynamic structure safely).\n"
        " - Normalize relevant metrics (success_rate, average_total_time / latency variants, citation counts, tokens, retries, error distributions, etc.).\n"
        f" - Design up to {max_charts} clear, non-redundant charts that best illuminate performance trade-offs (e.g., bar, box, strip, timeline, stacked failure reasons).\n"
        " - Prefer concise, information-dense layouts; avoid duplicating identical data in multiple forms.\n"
        " - Name each output PNG: analysis_<slug>.png (lowercase, hyphen slugs).\n"
        " - If metrics missing, skip gracefully (do NOT fail).\n"
        " - Include at least one chart that conveys distribution/variance if timing arrays exist.\n"
        " - After generating charts, output a short INSIGHTS section (bullets, max ~10) focusing on comparative findings, *not* raw values repetition.\n"
        "Rules & Constraints:\n"
        " - NEVER embed base64 image data in the reply.\n"
        " - Use matplotlib and/or seaborn; install quietly if missing.\n"
        " - Guard against division by zero and absent keys.\n"
        " - Do not exceed the chart cap; merge related metrics where feasible.\n"
        " - Avoid personally identifiable information.\n"
        "Return just the narrative + confirmation the files were saved."
    )


def _detect_test_scenario(comparison: Dict[str, Any]) -> str:
    """Detect the test scenario from comparison data to create meaningful file names.
    
    Returns a descriptive name for the test scenario based on the data patterns.
    """
    # Check if we have foundry_agents and openai_assistants data
    has_foundry = "foundry_agents" in comparison
    has_assistants = "openai_assistants" in comparison
    
    # Look for vector store mode indicators in the data
    vector_store_mode = None
    search_mode = None
    
    if has_assistants and "results" in comparison["openai_assistants"]:
        assistant_results = comparison["openai_assistants"]["results"]
        if assistant_results and len(assistant_results) > 0:
            first_result = assistant_results[0]
            vector_store_mode = first_result.get("vector_store_mode")
            search_results_count = first_result.get("search_results_count", 0)
            
            # Determine RAG pattern
            if vector_store_mode is True:
                search_mode = "Built-in File Search Tool"
            elif search_results_count > 0:
                search_mode = "Azure AI Search RAG"
            else:
                search_mode = "Vector Store RAG"
    
    # Check foundry_agents data for additional context
    if has_foundry and "raw_data" in comparison["foundry_agents"]:
        foundry_data = comparison["foundry_agents"]["raw_data"]
        if foundry_data and len(foundry_data) > 0:
            # Look for context_time to distinguish RAG patterns
            context_time = foundry_data[0].get("context_time", 0)
            if context_time > 0 and search_mode is None:
                search_mode = "Azure AI Search RAG"
            elif context_time == 0 and search_mode is None:
                search_mode = "Built-in File Search Tool"
    
    # Construct scenario name
    if search_mode:
        if has_foundry and has_assistants:
            return f"Agents vs Assistants API - {search_mode}"
        elif has_foundry:
            return f"Agents API - {search_mode}"
        elif has_assistants:
            return f"Assistants API - {search_mode}"
    
    # Fallback names
    if has_foundry and has_assistants:
        return "Agents vs Assistants API Comparison"
    elif has_foundry:
        return "Agents API Performance Test"
    elif has_assistants:
        return "Assistants API Performance Test"
    else:
        return "API Performance Comparison"


async def analyze_with_agent(
    comparison: Dict[str, Any], *, 
    instructions_override: Optional[str] = None,
    run_dir: Optional[Path] = None
) -> Optional[str]:
    """Analyze comparison data via Code Interpreter enabled agent.

    Parameters
    ----------
    comparison : dict
        Raw comparison JSON data structure.
    instructions_override : str | None
        Optional custom instruction block replacing default flexible prompt.
    run_dir : Path | None
        Optional specific run directory to save artifacts in. If None, creates timestamped directory.

    Returns
    -------
    Optional[str]
        Path to first discovered visualization PNG (additional ones logged),
        or None if remote analysis disabled / failed / produced no charts.
    """
    if os.getenv("ANALYSIS_AGENT_ENABLE", "true").lower() != "true":
        logger.info("Analysis agent disabled via ANALYSIS_AGENT_ENABLE=false")
        return None

    project_endpoint = os.getenv("AI_FOUNDRY_PROJECT_ENDPOINT") or os.getenv("PROJECT_ENDPOINT")
    if not project_endpoint:
        logger.warning("Project endpoint missing; skipping remote analysis")
        return None

    try:
        credential = DefaultAzureCredential()
        project_client = AIProjectClient(endpoint=project_endpoint, credential=credential)
        agents_client = project_client.agents

    # Persist comparison JSON to file then upload
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Use the provided run_dir if available, otherwise use RESULTS_DIR
        if run_dir:
            json_path = run_dir / f"comparison_raw_{timestamp}.json"
        else:
            json_path = RESULTS_DIR / f"comparison_raw_{timestamp}.json"
        with open(json_path, 'w') as f:
            json.dump(comparison, f, indent=2)

        upload = project_client.agents.files.upload_and_poll(
            file_path=str(json_path), purpose=FilePurpose.AGENTS
        )

        model_deployment = (
            os.getenv("ANALYSIS_AGENT_MODEL_DEPLOYMENT")
            or os.getenv("AGENTS_MODEL_DEPLOYMENT")
            or "gpt-4.1"  # Use the correct deployed model
        )

        # Build instructions based on Microsoft Docs patterns
        max_charts = int(os.getenv("ANALYSIS_AGENT_MAX_CHARTS", "6") or 6)
        require_plan = os.getenv("ANALYSIS_AGENT_REQUIRE_PLAN", "true").lower() == "true"
        
        # Detect test scenario from data to create meaningful file names
        test_scenario = _detect_test_scenario(comparison)
        scenario_prefix = test_scenario.lower().replace(" ", "_").replace("-", "_")
        
        # Use comprehensive visualization instructions with clear scenario mapping
        instructions = instructions_override or (
            f"You are analyzing performance comparison data for: **{test_scenario}**\n\n"
            "The JSON contains API performance data comparing Azure AI Foundry Agents API vs Azure OpenAI Assistants API. "
            "CRITICAL: All file names must start with the scenario prefix to clearly identify what test was performed.\n\n"
            "**REQUIRED FILE NAMING CONVENTION:**\n"
            f"- All PNG files MUST start with '{scenario_prefix}_' followed by descriptive names\n"
            f"- Examples: '{scenario_prefix}_overall_comparison.png', '{scenario_prefix}_per_iteration_timing.png'\n"
            "- Use lowercase, underscores for spaces, be descriptive but concise\n\n"
            "**ANALYSIS TASKS:**\n"
            "1. Load and analyze the JSON data structure dynamically\n"
            "2. Create comprehensive visualizations showing:\n"
            f"   - **{scenario_prefix}_overall_comparison.png**: Bar chart comparing success rates, latencies, citations\n"
            f"   - **{scenario_prefix}_per_iteration_timing.png**: Line/scatter plot showing response times per iteration\n"
            f"   - **{scenario_prefix}_response_time_distribution.png**: Box plot showing variance and reliability\n"
            f"   - **{scenario_prefix}_success_vs_failure.png**: Stacked bar chart of success/failure rates\n"
            f"   - **{scenario_prefix}_citation_performance.png**: Citation counts and extraction rates\n"
            "3. Use professional matplotlib/seaborn styling with clear titles mentioning the test scenario\n"
            "4. Include chart titles that reference the specific RAG pattern being tested\n"
            "5. Add statistical annotations (means, medians, 95th percentiles) where relevant\n"
            "6. Handle missing data gracefully - skip charts if data unavailable but mention in summary\n\n"
            "**CHART FORMATTING REQUIREMENTS FOR READABILITY:**\n"
            "- Set figure size to (12, 8) minimum for readability: plt.figure(figsize=(12, 8))\n"
            "- Use font sizes: title=16, labels=14, ticks=12, annotations=10\n"
            "- Rotate x-axis labels if needed: plt.xticks(rotation=45, ha='right')\n"
            "- Add padding: plt.tight_layout(pad=2.0)\n"
            "- Use high DPI: plt.savefig(filename, dpi=300, bbox_inches='tight')\n"
            "- Ensure text doesn't overlap by adjusting spacing and positioning\n"
            "- Use contrasting colors and avoid overlapping text annotations\n"
            "- Position statistical annotations clearly without overlap\n"
            "- For box plots: space annotations vertically, use smaller fonts for stats\n"
            "- Test all text positioning before saving charts\n\n"
            "**DATA INTERPRETATION:**\n"
            "- Look for 'vector_store_mode' field to distinguish RAG patterns\n"
            "- vector_store_mode=true means built-in file_search tool (vector store RAG)\n"
            "- vector_store_mode=false means Azure AI Search RAG\n"
            "- Include this context in chart titles and axis labels\n\n"
            "**FINAL REQUIREMENTS:**\n"
            f"- EVERY PNG filename MUST start with '{scenario_prefix}_'\n"
            "- Chart titles should include the test scenario name\n"
            "- Provide insights summary focusing on which RAG approach performs better\n"
            "- If both APIs use the same RAG pattern, focus on API performance differences\n"
        )

        # Create agent with Code Interpreter tool (following Microsoft Docs pattern)
        agent = agents_client.create_agent(
            model=model_deployment,
            name="comparison-analysis-agent",
            instructions=instructions,
            tools=CodeInterpreterTool().definitions,
        )
        logger.info(f"Created agent, agent ID: {agent.id}")

        # Create thread
        thread = agents_client.threads.create()
        logger.info(f"Created thread, thread ID: {thread.id}")

        # Create attachment for the uploaded file
        attachment = MessageAttachment(file_id=upload.id, tools=CodeInterpreterTool().definitions)

        # Create message with file attachment and scenario context
        message = agents_client.messages.create(
            thread_id=thread.id,
            role="user",
            content=(
                f"Please analyze the uploaded JSON file (ID: {upload.id}) for the test scenario: {test_scenario}\n\n"
                f"Create comprehensive visualizations with filenames starting with '{scenario_prefix}_' "
                "that clearly show the performance comparison between the APIs for this specific RAG pattern. "
                "Make sure to include the test scenario name in chart titles and provide insights about "
                "which approach performs better."
            ),
            attachments=[attachment],
        )
        logger.info(f"Created message with attachment")

        # Create and run the agent
        run = agents_client.runs.create(
            thread_id=thread.id,
            agent_id=agent.id
        )
        thread_id = thread.id
        # Poll only if still processing (run is synchronous object, not awaitable)
        if run.status in ["queued", "in_progress", "cancelling"]:
            # Use synchronous polling
            import time
            start_time = time.time()
            timeout = 300.0  # 5 minutes
            while run.status in ["queued", "in_progress", "cancelling"]:
                if time.time() - start_time > timeout:
                    logger.warning("Analysis agent run timed out")
                    break
                time.sleep(2.0)  # Poll every 2 seconds
                run = agents_client.runs.get(thread_id=thread_id, run_id=run.id)

        if run.status != "completed":
            logger.warning(f"Analysis agent run finished with status {run.status}")

        # Retrieve messages using Microsoft Docs pattern
        messages = agents_client.messages.list(thread_id=thread_id)
        logger.info(f"Retrieved messages from thread {thread_id}")

        # Extract files using the documented pattern
        downloaded_files: List[str] = []
        image_candidates: List[str] = []
        # Use the provided run_dir if available, otherwise create a timestamped directory
        if run_dir:
            downloads_dir = run_dir
        else:
            downloads_dir = RESULTS_DIR / f"analysis_artifacts_{timestamp}"
        downloads_dir.mkdir(exist_ok=True)

        # Save every image file and other files from messages
        for msg in messages:
            # Save image files (following Microsoft Docs pattern)
            if hasattr(msg, 'image_contents'):
                for img in msg.image_contents:
                    file_id = img.image_file.file_id
                    file_name = f"{file_id}_image_file.png"
                    try:
                        save_path = downloads_dir / file_name
                        agents_client.files.save(file_id=file_id, file_name=file_name, target_dir=str(downloads_dir))
                        downloaded_files.append(str(save_path))
                        image_candidates.append(str(save_path))
                        logger.info(f"Saved image file: {save_path}")
                    except Exception as save_ex:
                        logger.debug(f"Failed to save image file {file_id}: {save_ex}")

            # Extract file path annotations
            if hasattr(msg, 'file_path_annotations'):
                for ann in msg.file_path_annotations:
                    logger.info(f"File annotation - Type: {ann.type}, File ID: {ann.file_path.file_id}")
                    file_id = ann.file_path.file_id
                    file_name = f"{file_id}_annotation_file"
                    try:
                        # Try to determine file extension from annotation text or default to .png
                        if '.png' in ann.text.lower():
                            file_name += '.png'
                        elif '.jpg' in ann.text.lower() or '.jpeg' in ann.text.lower():
                            file_name += '.jpg'
                        else:
                            file_name += '.png'  # Default for charts
                        save_path = downloads_dir / file_name
                        agents_client.files.save(file_id=file_id, file_name=file_name, target_dir=str(downloads_dir))
                        downloaded_files.append(str(save_path))
                        if file_name.lower().endswith(('.png', '.jpg', '.jpeg')):
                            image_candidates.append(str(save_path))
                        logger.info(f"Saved annotated file: {save_path}")
                    except Exception as save_ex:
                        logger.debug(f"Failed to save annotated file {file_id}: {save_ex}")

        # Fallback: extract file IDs from message content and attempt download
        if not downloaded_files:
            file_ids = _extract_file_ids_from_messages(messages)
            for fid in file_ids:
                try:
                    file_name = f"{fid}_generated_file.png"
                    save_path = downloads_dir / file_name
                    agents_client.files.save(file_id=fid, file_name=file_name, target_dir=str(downloads_dir))
                    downloaded_files.append(str(save_path))
                    image_candidates.append(str(save_path))
                    logger.info(f"Saved file via fallback: {save_path}")
                except Exception as fallback_ex:
                    logger.debug(f"Fallback save failed for {fid}: {fallback_ex}")

        # Serialize transcript for diagnostics
        def _json_default(o):  # local helper
            import datetime as _dt
            if isinstance(o, (_dt.datetime, _dt.date)):
                return o.isoformat()
            return str(o)

        transcript = {
            'thread_id': thread_id,
            'run_id': run.id,
            'run_status': run.status,
            'messages': [_serialize_message(m) for m in messages],
            'downloaded_files': downloaded_files,
        }
        # Save transcript in the same directory as artifacts
        if run_dir:
            transcript_path = run_dir / f"analysis_transcript_{timestamp}.json"
        else:
            transcript_path = RESULTS_DIR / f"analysis_transcript_{timestamp}.json"
        try:
            with open(transcript_path, 'w', encoding='utf-8') as tf:
                json.dump(transcript, tf, indent=2, ensure_ascii=False, default=_json_default)
            logger.info(f"Saved analysis transcript -> {transcript_path}")
        except Exception as tr_ex:
            logger.warning(f"Failed to write transcript file: {tr_ex}")

        # Cleanup resources (following Microsoft Docs teardown pattern)
        try:
            agents_client.files.delete(file_id=upload.id)
            logger.info("Deleted uploaded file")
            agents_client.delete_agent(agent.id)
            logger.info("Deleted agent")
        except Exception as cleanup_ex:
            logger.debug(f"Cleanup failed: {cleanup_ex}")

        if downloaded_files:
            logger.info("Downloaded %d artifact(s): %s", len(downloaded_files), downloaded_files)
            if image_candidates:
                logger.info("Image candidates: %s", image_candidates)
                return image_candidates[0]
            # Return first generic artifact path if no image
            return downloaded_files[0]

        logger.warning("Analysis agent produced no downloadable artifacts")
        return None

    except Exception as e:
        logger.error(f"Remote analysis failed: {e}")
        return None
