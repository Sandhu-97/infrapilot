ARG TERRAFORM_VERSION=1.10.5

FROM python:3.12-slim

ARG TERRAFORM_VERSION
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl unzip openssh-client \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_amd64.zip" -o /tmp/terraform.zip \
    && unzip /tmp/terraform.zip -d /usr/local/bin \
    && rm /tmp/terraform.zip \
    && terraform version

WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir ansible-core

COPY backend/app ./app

COPY backend/entrypoint.sh ./entrypoint.sh
COPY terraform ./terraform
COPY ansible ./ansible
RUN chmod +x ./entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
