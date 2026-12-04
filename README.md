# GitHubDriven

## Overview
GitHubDriven is a serverless automation platform that listens to GitHub webhook events to trigger CI/CD pipelines, provisioning infrastructure and deploying applications without manual intervention.

## Tech Stack
- **Backend**: Node.js, Express, Serverless Framework, AWS Lambda
- **Infrastructure**: AWS API Gateway, DynamoDB, S3, CloudFormation
- **CI/CD**: GitHub Actions, Docker
- **Frontend** (optional): React, Vite
- **Database**: PostgreSQL (RDS)

## Architecture & Features
- **Webhook Listener**: Secure endpoint receives GitHub events.
- **Event Processor**: Parses payloads, determines pipeline steps.
- **Pipeline Orchestrator**: Executes Docker containers or Lambda functions for build, test, and deploy stages.
- **Infrastructure as Code**: Uses CloudFormation templates to provision resources dynamically.
- **Scalable Execution**: Stateless Lambda functions ensure horizontal scaling.
- **Audit Logging**: Stores execution metadata in DynamoDB.

## Quick Setup
1. Clone the repo: `git clone https://github.com/yourorg/GitHubDriven.git`
2. Install dependencies: `cd GitHubDriven && npm ci`
3. Configure environment variables (`.env`):
   - `GITHUB_WEBHOOK_SECRET`
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
   - `DB_CONNECTION_STRING`
4. Deploy infrastructure: `npx serverless deploy`
5. Start local development: `npm run dev`
6. Register the webhook URL with your GitHub repository settings.

## Contributing
Submit pull requests with clear descriptions. Ensure all tests pass: `npm test`.