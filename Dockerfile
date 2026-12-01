FROM node:22-bookworm-slim AS tools

WORKDIR /tools
COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile --production

FROM python:3.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    sqlite3 sqlite3-tools git ca-certificates libstdc++6 && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

COPY --from=tools /usr/local/bin/node /usr/local/bin/node
COPY --from=tools /tools/node_modules /tools/node_modules
ENV PATH="/tools/node_modules/.bin:${PATH}"

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python3", "update.py"]
