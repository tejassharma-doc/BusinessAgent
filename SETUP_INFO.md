# BusinessAgent Setup Information

## Server Details
- **Server IP**: 35.200.246.214
- **Base Directory**: /home/ubuntu/BusinessAgent

## Installed Components

### 1. Hermes Agent
- **Version**: v0.17.0
- **Installation Path**: ~/.hermes/hermes-agent
- **Configuration**: ~/.hermes/config.yaml
- **Run Command**: `cd ~/.hermes/hermes-agent && ~/.hermes/bin/uv run hermes`

### 2. Ollama (Local LLM Server)
- **Service**: Running via systemd
- **API Endpoint**: http://localhost:11434/v1
- **Status Check**: `systemctl status ollama`

### 3. LLM Model: gemma4-e4b
- **Model Name**: gemma4-e4b:latest
- **Model Size**: 5.2 GB
- **Provider**: Local Ollama
- **List Models**: `ollama list`
- **Test Command**: `ollama run gemma4-e4b "Hello"`

### 4. Repositories
- **hermes-agent**: /home/ubuntu/BusinessAgent/hermes-agent
- **hindsight**: /home/ubuntu/BusinessAgent/hindsight

## Configuration

Hermes Agent is configured to use the local gemma4-e4b model via Ollama

## Usage

### Start Hermes Agent
```bash
cd ~/.hermes/hermes-agent
~/.hermes/bin/uv run hermes
```

### Test Ollama Model Directly
```bash
curl -X POST http://localhost:11434/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d "{\"model\": \"gemma4-e4b\", \"messages\": [{\"role\": \"user\", \"content\": \"Hello\"}]}"
```

## Notes
- The server does not have a GPU, so Ollama runs in CPU-only mode
- gemma4-e4b model was already present on the server
- gemma2:9b model was also downloaded as backup
