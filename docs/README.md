# Azure RAG API Comparison

This project provides a simplified framework for comparing the performance of Azure AI Foundry Agents API and Azure OpenAI Assistants API for Retrieval-Augmented Generation (RAG) scenarios.

## Project Structure

- `src/`: Contains the core Python scripts for the comparison.
  - `run_comparison.py`: The main script to execute the comparison tests.
  - `azure_foundry_agents_test.py`: Test harness for the Azure AI Foundry Agents API.
  - `azure_openai_assistants_test.py`: Test harness for the Azure OpenAI Assistants API.
- `docs/`: Contains this README file.
- `requirements.txt`: The Python dependencies for this project.
- `.vulture_whitelist.py`: Whitelist for the Vulture static analysis tool.

## How to Run

1. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

2. **Set up your environment:**
   - Create a `.env` file in the root of the project.
   - Add the following environment variables to the `.env` file:

     ```env
     AZURE_OPENAI_ENDPOINT="your_azure_openai_endpoint"
     ASSISTANTS_MODEL_DEPLOYMENT="your_assistants_model_deployment"
     PROJECT_ENDPOINT="your_project_endpoint"
     AGENTS_MODEL_DEPLOYMENT="your_agents_model_deployment"
     AZURE_SEARCH_ENDPOINT="your_azure_search_endpoint"
     AZURE_SEARCH_INDEX="your_azure_search_index"
     ```

3. **Run the comparison:**

   ```bash
   python src/run_comparison.py
   ```
