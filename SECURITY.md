# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability in DoshaSense, please report it responsibly:

1. **Do not open a public issue** for security vulnerabilities
2. Email the maintainers directly with details
3. Include steps to reproduce if possible
4. Allow reasonable time for assessment and remediation

## Security Considerations

### Data Handling
- **Local-first architecture**: All data stays on the local machine
- **No external API calls required** for core functionality
- **Optional LLM integration** only via explicit environment configuration
- **No authentication** in current prototype (single-user local demo)

### Document Processing
- Maximum upload size: 25 MB
- Supported formats: PDF, DOCX, TXT, Markdown, HTML
- SHA-256 integrity verification for files and passages
- Duplicate detection prevents re-indexing identical files
- Sensitive document flagging in metadata

### Known Security Boundaries
- No web browsing or external data fetching
- No arbitrary code execution from documents
- Retrieved text treated as untrusted evidence
- No diagnosis, prescription, or clinical decision output
- Human review required before any action on generated dossiers

### Environment Variables
Optional LLM configuration (not required):
- `DOSHASENSE_LLM_BASE_URL` - OpenAI-compatible endpoint
- `DOSHASENSE_LLM_API_KEY` - API key for LLM provider
- `DOSHASENSE_LLM_MODEL` - Model identifier

**Never commit real credentials to version control.** Use `.env.example` as a template.

## Disclaimer

DoshaSense is an **academic prototype** for research and demonstration purposes only. It:
- Does not provide medical advice, diagnosis, or treatment recommendations
- Does not establish clinical truth or legal validity
- Processes only synthetic demonstration documents
- Requires human review for any generated output