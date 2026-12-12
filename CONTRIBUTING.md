# Contributing to Secure IoT Temperature Monitoring with Blockchain

Thank you for your interest in contributing! Whether you are fixing a bug, improving documentation, or adding a new storage backend or alert rule, your contributions are welcome.

## Development Setup

1. Fork and clone the repository:
   ```bash
   git clone https://github.com/<your-username>/iot-blockchain-project.git
   cd iot-blockchain-project
   ```

2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\pip install -r requirements.txt
   .venv\Scripts\pip install -e iotchain/
   # Linux/macOS:
   .venv/bin/pip install -r requirements.txt
   .venv/bin/pip install -e iotchain/
   ```

3. Run the test suite to verify everything passes before making changes:
   ```bash
   pytest tests/ -v
   ```

## Coding Guidelines

- **Core Library Independence (`iotchain/`)**: Keep `iotchain/` framework-free. Do not import FastAPI, MQTT, or web libraries inside `iotchain/`.
- **Type Hints & Docstrings**: Add Python type hints and clear docstrings to all public classes, functions, and methods.
- **No Hard-Coded Secrets**: Never commit real API keys, passwords, or production secrets. Use `config.yaml`, `devices.json` (demo keys only), or environment variables.
- **Tests**: Add or update `pytest` tests in `tests/` for any new feature or bug fix, and ensure all tests pass.

## Submitting a Pull Request

1. Create a feature branch (`git checkout -b feat/my-feature`).
2. Commit your changes with clear, concise messages.
3. Push to your fork and open a Pull Request describing what changed and why.
