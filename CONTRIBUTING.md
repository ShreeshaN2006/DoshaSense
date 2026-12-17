# Contributing to DoshaSense

Thank you for your interest in contributing to DoshaSense. This document outlines the contribution process.

## Code of Conduct

By participating in this project, you agree to abide by our Code of Conduct. Please be respectful and constructive in all interactions.

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/your-username/DoshaSense.git`
3. Create a feature branch: `git checkout -b feature/your-feature-name`
4. Make your changes
5. Run tests: `.venv\Scripts\python.exe -m pytest -v`
6. Commit your changes with a clear message
7. Push to your fork: `git push origin feature/your-feature-name`
8. Open a Pull Request

## Development Setup

```powershell
# Create virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Seed demo data
python -m backend.seed_demo

# Run tests
python -m pytest -v

# Start development server
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

## Pull Request Guidelines

- **Title**: Use a clear, descriptive title (e.g., "Add support for new document format")
- **Description**: Explain the problem and solution
- **Tests**: Include tests for new functionality
- **Documentation**: Update relevant documentation
- **Commits**: Keep commits atomic and well-described

## Areas for Contribution

- Additional document format support
- Improved retrieval algorithms
- Enhanced verification agents
- Better multilingual support
- UI/UX improvements
- Test coverage expansion
- Documentation improvements

## Reporting Issues

Use the GitHub Issues tab to report bugs or request features. Please include:

- Steps to reproduce
- Expected vs actual behavior
- Environment details (OS, Python version)
- Relevant logs or screenshots

## License

By contributing, you agree that your contributions will be licensed under the project's license.