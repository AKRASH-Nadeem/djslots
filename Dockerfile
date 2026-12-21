FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install the local djslots checkout together with the demo's integrations.
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY example_project/requirements.txt ./example_project/requirements.txt
RUN pip install --no-cache-dir -e . -r example_project/requirements.txt

COPY example_project ./example_project

EXPOSE 8000

CMD ["sh", "-c", "python example_project/manage.py migrate && python example_project/manage.py check_slots && python example_project/manage.py runserver 0.0.0.0:8000"]
