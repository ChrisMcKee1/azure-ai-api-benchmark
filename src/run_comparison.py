#!/usr/bin/env python3
"""
Azure RAG API Performance Comparison - Customer Demo
====================================================

🎯 CUSTOMER DEMO READY - One Command Launch
Compare Azure AI Foundry Agents API vs Azure OpenAI Assistants API
for RAG scenarios using Azure AI Search.

Usage:
    python run_comparison.py

What this does:
- Runs both API tests in parallel
- Compares performance metrics side-by-side
- Generates clear winner determination
- Creates visualization showing results
- Saves customer-ready results

Requirements:
    All dependencies inlined in individual test files
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any
from pathlib import Path
# Local matplotlib visualization removed; analysis handled by analysis_agent code interpreter


async def run_comparison():
    """Run side-by-side comparison of both APIs"""
    print("🎯 AZURE RAG API PERFORMANCE COMPARISON")
    print("=" * 70)
    print("📊 Pattern: Azure AI Search RAG")
    print("🔍 APIs: Foundry Agents vs OpenAI Assistants")
    print("🕐 Starting comparison...")
    print("=" * 70)
    print()

    # Create run directory at the start for this entire comparison
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    project_root = Path(__file__).parent.parent
    results_dir = project_root / "results"
    run_dir = results_dir / f"run_{timestamp}"
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"📁 Run directory created: {run_dir}")

    try:
        # Import the test modules
        from azure_foundry_agents_test import AzureFoundryAgentsTest
        from azure_openai_assistants_test import AzureOpenAIAssistantsTest

        # Initialize test harnesses
        foundry_test = AzureFoundryAgentsTest()
        assistants_test = AzureOpenAIAssistantsTest()

        # Initialize both APIs
        print("🔧 Initializing APIs...")
        foundry_init = await foundry_test.initialize()
        assistants_init = await assistants_test.initialize()

        if not foundry_init:
            print("❌ Foundry Agents API initialization failed")
            return None

        if not assistants_init:
            print("❌ OpenAI Assistants API initialization failed")
            return None

        print("✅ Both APIs initialized successfully")
        print()

        # Run tests sequentially to avoid rate limits
        print("🤖 Running Foundry Agents API tests...")
        foundry_results = await foundry_test.run_tests()

        print("\n🎯 Running OpenAI Assistants API tests...")
        assistants_results = await assistants_test.run_tests()

        # Cleanup
        await foundry_test.cleanup()
        await assistants_test.cleanup()

        # Convert TestResults dataclasses to dictionaries for JSON serialization
        def convert_test_results(results):
            if hasattr(results, '__dict__'):
                # Handle the actual TestResults dataclass structure
                # Normalize success_rate to 0-100 range for consistent comparison
                success_rate = results.success_rate
                if success_rate <= 1.0:
                    # Convert decimal (0.0-1.0) to percentage (0-100)
                    success_rate = success_rate * 100

                return {
                    "success_rate": success_rate,
                    "successful_tests": getattr(results, 'successful_tests',
                                               getattr(results, 'successful_requests', 0)),
                    "total_tests": getattr(results, 'total_tests',
                                          getattr(results, 'total_requests', 0)),
                    "average_api_time": results.average_api_time,
                    "average_total_time": results.average_total_time,
                    "average_citations": results.average_citations,
                    "failures": getattr(results, 'failures', []),
                    "results": getattr(results, 'raw_data', getattr(results, 'results', []))
                }
            return results

        # Build combined comparison data
        comparison_data = {
            "timestamp": datetime.now().isoformat(),
            "foundry_agents": convert_test_results(foundry_results),
            "openai_assistants": convert_test_results(assistants_results),
        }

        # Save the combined results to the run directory
        results_file = run_dir / f"api_comparison_results_{timestamp}.json"
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(comparison_data, f, indent=2)
        print(f"📁 Combined results saved: {results_file}")

        # Send both API results to the analysis agent for visualization
        viz_path = None
        try:
            from analysis_agent import analyze_with_agent
            viz_path = await analyze_with_agent(comparison_data, run_dir=run_dir)
            if viz_path:
                print(f"🧪 Analysis complete. Visualizations saved to: {run_dir}")
        except ImportError:
            print("⚠️ Analysis agent module missing; skipping remote analysis")
        except Exception as rex:
            print(f"⚠️ Remote analysis failed: {rex}")

        # Generate and display summary
        comparison_summary = generate_comparison(
            comparison_data["foundry_agents"], 
            comparison_data["openai_assistants"]
        )
        display_results(comparison_summary)

        return comparison_data

    except ImportError as e:
        print(f"❌ Import Error: {e}")
        print("💡 Ensure both test files are in the same directory")
        return None
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        return None


def generate_comparison(foundry_results: Dict[str, Any], assistants_results: Dict[str, Any]) -> Dict[str, Any]:
    """Generate side-by-side comparison of results"""

    # Determine winner based on multiple criteria
    foundry_success = foundry_results['success_rate']
    assistants_success = assistants_results['success_rate']

    foundry_speed = foundry_results['average_api_time']
    assistants_speed = assistants_results['average_api_time']

    foundry_citations = foundry_results['average_citations']
    assistants_citations = assistants_results['average_citations']

    # Winner determination logic
    winner = "Tie"
    winner_reason = ""

    if foundry_success > assistants_success:
        winner = "Azure AI Foundry Agents API"
        winner_reason = f"Higher success rate ({foundry_success:.1f}% vs {assistants_success:.1f}%)"
    elif assistants_success > foundry_success:
        winner = "Azure OpenAI Assistants API"
        winner_reason = f"Higher success rate ({assistants_success:.1f}% vs {foundry_success:.1f}%)"
    elif foundry_success == assistants_success and foundry_success > 0:
        # If success rates are equal, compare speed
        if assistants_speed < foundry_speed:
            winner = "Azure OpenAI Assistants API"
            winner_reason = f"Faster response time ({assistants_speed:.2f}s vs {foundry_speed:.2f}s)"
        elif foundry_speed < assistants_speed:
            winner = "Azure AI Foundry Agents API"
            winner_reason = f"Faster response time ({foundry_speed:.2f}s vs {assistants_speed:.2f}s)"

    return {
        "timestamp": datetime.now().isoformat(),
        "foundry_agents": foundry_results,
        "openai_assistants": assistants_results,
        "comparison_summary": {
            "winner": winner,
            "winner_reason": winner_reason,
            "foundry_success_rate": foundry_success,
            "assistants_success_rate": assistants_success,
            "foundry_avg_latency": foundry_speed,
            "assistants_avg_latency": assistants_speed,
            "foundry_avg_citations": foundry_citations,
            "assistants_avg_citations": assistants_citations
        }
    }


def display_results(comparison: Dict[str, Any]):
    """Display comparison results in customer-friendly format"""
    summary = comparison["comparison_summary"]

    print("\n📊 PERFORMANCE COMPARISON RESULTS")
    print("=" * 70)

    # Success rates
    print("🤖 FOUNDRY AGENTS API:")
    print(f"   Success Rate: {summary['foundry_success_rate']:.1f}%")
    print(f"   Avg Latency: {summary['foundry_avg_latency']:.2f}s")
    print(f"   Avg Citations: {summary['foundry_avg_citations']:.1f}")
    print()

    print("🎯 OPENAI ASSISTANTS API:")
    print(f"   Success Rate: {summary['assistants_success_rate']:.1f}%")
    print(f"   Avg Latency: {summary['assistants_avg_latency']:.2f}s")
    print(f"   Avg Citations: {summary['assistants_avg_citations']:.1f}")
    print()

    # Winner
    print(f"🏆 WINNER: {summary['winner']}")
    if summary['winner_reason']:
        print(f"   Reason: {summary['winner_reason']}")
    print("=" * 70)


# Local visualization removed; analysis agent is the single source for chart generation.


async def main():
    """Main entry point"""
    await run_comparison()


if __name__ == "__main__":
    asyncio.run(main())
