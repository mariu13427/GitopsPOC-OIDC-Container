{% if values.isCustomApp %}
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Labels for metadata
LABEL org.opencontainers.image.title="${{ values.name }}"
LABEL org.opencontainers.image.description="${{ values.description }}"
LABEL app.tier="${{ values.tier }}"
LABEL app.bu="${{ values.businessUnit }}"
LABEL app.owner="${{ values.owner }}"
LABEL app.team="${{ values.team }}"

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:8000/health')"

# Run application
CMD ["python", "app.py"]
{% endif %}
