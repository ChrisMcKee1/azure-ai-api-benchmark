# Contributing to Azure AI API Benchmark

We welcome contributions to improve this Azure AI API performance comparison framework! This document provides guidelines for contributing.

## 🎯 Project Mission

This project provides production-grade performance comparisons between Azure AI Foundry Agents API and Azure OpenAI Assistants API for RAG scenarios, with comprehensive telemetry and AI-powered analysis.

## 🛠️ Development Setup

### Prerequisites

- Python 3.12 or higher
- Azure subscription with AI Foundry and OpenAI services
- Git

### Local Development

1. **Clone the repository:**
   ```bash
   git clone https://github.com/your-username/azure-ai-api-benchmark.git
   cd azure-ai-api-benchmark
   ```

2. **Create virtual environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .\.venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your Azure credentials
   ```

5. **Run tests:**
   ```bash
   python src/run_comparison.py
   ```

## 📋 Contributing Guidelines

### Code Quality Standards

- **Code Style**: Follow PEP 8 standards
- **Linting**: Use pylint (target score: 9.5+)
- **Dead Code**: Use vulture to detect unused code
- **Type Hints**: Include type annotations
- **Documentation**: Update docs for any changes

### Testing Requirements

- **Test Parity**: Both API harnesses must implement identical test scenarios
- **Telemetry**: Maintain OpenTelemetry instrumentation consistency
- **Performance**: Ensure accurate timing measurements (API Time vs Total Time)
- **Data Structure**: Use standardized "results" key in output

### Pull Request Process

1. **Fork** the repository
2. **Create** a feature branch: `git checkout -b feature/your-feature-name`
3. **Write** tests for new functionality
4. **Run** the full test suite and ensure it passes
5. **Update** documentation if needed
6. **Lint** your code: `python -m pylint src/`
7. **Check** for dead code: `python -m vulture . --min-confidence 80`
8. **Commit** with descriptive messages
9. **Push** to your fork and submit a Pull Request

### Commit Message Format

```
type: Brief description

- Detailed explanation if needed
- Use bullet points for multiple changes
- Reference issues: Fixes #123
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

## 🔧 Areas for Contribution

### High Priority

- **New API Endpoints**: Add support for additional Azure AI services
- **Performance Optimizations**: Improve test execution speed
- **Visualization Enhancements**: Add new chart types or metrics
- **Documentation**: Improve setup guides, troubleshooting

### Medium Priority

- **Test Scenarios**: Add new RAG patterns or use cases
- **Telemetry**: Enhance OpenTelemetry instrumentation
- **CI/CD**: Add GitHub Actions workflows
- **Error Handling**: Improve resilience and error reporting

### Architecture Guidelines

- **Mirror Design**: Maintain identical interfaces between API harnesses
- **Environment-Driven**: Use environment variables for configuration
- **Telemetry Consistency**: Use standardized span/metric naming
- **Clean Architecture**: Keep test harnesses isolated and reusable

## 🐛 Bug Reports

When reporting bugs, include:

- **Environment details** (Python version, OS, Azure region)
- **Minimal reproduction case**
- **Expected vs actual behavior**
- **Relevant logs or error messages**
- **Environment variables** (redacted credentials)

## 💡 Feature Requests

For new features:

- **Use case description**: Why is this needed?
- **Proposed implementation**: High-level approach
- **Backwards compatibility**: Impact on existing users
- **Testing approach**: How to validate the feature

## 📖 Documentation

- **README.md**: Main project documentation
- **docs/README.md**: Detailed setup and usage
- **`.github/copilot-instructions.md`**: AI agent guidelines
- **Code comments**: Inline documentation for complex logic

## ⚖️ License

By contributing, you agree that your contributions will be licensed under the MIT License.

## 🤝 Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help newcomers get started
- Maintain professional communication

## 🔍 Code Review Process

All contributions go through code review:

1. **Automated checks**: Linting, tests, formatting
2. **Manual review**: Architecture, performance, documentation
3. **Testing**: Verify in Azure environment if possible
4. **Approval**: Two approvals required for merge

## 📞 Getting Help

- **Issues**: Open GitHub issues for bugs or questions
- **Discussions**: Use GitHub Discussions for general questions
- **Documentation**: Check docs/ directory first

Thank you for contributing to Azure AI API Benchmark! 🚀