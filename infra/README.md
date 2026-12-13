# Azure infrastructure

This is a **private portfolio deployment**, not a public production service. Terraform creates one Ubuntu 24.04 VM, a persistent OS disk, a static public IP and a virtual network. A network security group allows SSH only from your chosen public IPv4 address. All other inbound traffic is denied. App ports remain on the VM's localhost; reach the frontend through an encrypted SSH tunnel. The backend still needs outbound internet for restaurant pages and OpenAI.

A single VM fits the existing SQLite design: both containers run together and the database stays on a local Docker volume. No Kubernetes, shared network filesystem or extra database is needed. This is intentionally a small, single-instance deployment with downtime during updates and no high availability.

## Validate without Azure or spending money

Install Terraform 1.14+ (CI uses 1.14.1). From the repository root in PowerShell:

```powershell
cd infra
terraform init -backend=false
terraform fmt -check -recursive
terraform validate
terraform test
```

The tests use a mocked Azure provider. They check that password login is disabled, that only the administrator can reach SSH, and that broad SSH ranges are rejected. They create **no cloud resources**. Commit `.terraform.lock.hcl` when intentionally upgrading the provider; CI requires it and does not silently select a new version.

## Create infrastructure when ready

Requires an Azure subscription, Azure CLI, an existing SSH key and Terraform. VM, disk and public IP incur Azure charges; check your subscription's current pricing and quota before applying. Nothing in CI runs `apply` or deploys automatically.

```powershell
az login
az account set --subscription YOUR_SUBSCRIPTION_ID
cd infra
Copy-Item terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`: subscription, desired name/region, your current public IPv4 address followed by `/32`, and the contents of your **public** SSH key (`.pub`). Never paste the private key. Then:

```powershell
terraform init
terraform plan -out=deployment.tfplan
terraform apply deployment.tfplan
terraform output
```

The default size is `Standard_B2s`; regional/subscription availability can differ. The Ubuntu image tracks the latest patch of 24.04; review replacement plans before applying later image updates. Local Terraform state is ignored by Git and must be kept backed up and private. For collaboration, configure a restricted Azure Storage remote state backend first. No API credentials are stored in Terraform variables, cloud-init or outputs.

## Install the application

Use the SSH command printed by Terraform with the corresponding private key available to your local SSH client. On the VM (Linux shell):

```bash
sudo cloud-init status --wait
sudo docker compose version
git clone https://github.com/ChinchiLan/restaurant-menu-summarizer.git
cd restaurant-menu-summarizer
git checkout YOUR_REVIEWED_COMMIT_SHA
cp .env.example .env
chmod 600 .env
nano .env
sudo docker compose -f compose.yml up --build --wait --wait-timeout 180
```

Set a strong `API_KEY` and your `OPENAI_API_KEY` in the VM's `.env`, using the editor; do not put secrets in command history. Containers receive keys at runtime, never during image build. Only FastAPI receives the OpenAI key. Docker is installed from Ubuntu's package repositories by cloud-init. The administrator uses `sudo docker`; no user is added to the root-equivalent Docker group.

Back on your computer, run Terraform's `tunnel_command` in a separate terminal. Keep it open and visit **http://127.0.0.1:3002**. Port 3002 avoids colliding with your local development app on 3001. Stop the tunnel with Ctrl+C. If your public IP changes, update `admin_cidr` and apply the reviewed plan.

## Updates, logs and data

On the VM, check out a reviewed commit, then repeat `sudo docker compose -f compose.yml up --build --wait --wait-timeout 180`. Inspect logs with `sudo docker compose -f compose.yml logs -f`. Use `down` to stop the stack; it preserves the named volume. Never add `--volumes` unless you intend to delete the cache. Use the same Compose project name to reuse it.

The SQLite cache survives container recreation and VM restarts. It does **not** survive deletion/replacement of the VM's OS disk. Back up the database before replacing/destroying the VM if you need to preserve it. This cache contains re-extractable menu data, not saved user accounts/preferences.

To remove the paid infrastructure when finished, run `terraform plan -destroy` and review it, then `terraform destroy`. This also deletes the VM disk and its cache. Stopping containers does not stop VM billing; deleting the resources is a separate action. No teardown runs automatically.

## Remaining boundaries

This configuration has not been applied to a real Azure subscription. Provider validation and mock tests cannot verify Azure quotas, image availability, cloud-init completion or a real SSH connection. Docker builds and container integration run in GitHub CI because Docker is unavailable on the development machine.

Do not open app ports publicly as a shortcut. Before a public launch, add HTTPS, access/usage controls for paid extraction, network-enforced SSRF egress protection, monitoring and a backup strategy. The app's current URL checks do not fully prevent DNS rebinding. CI checks the code and images; it is not continuous deployment.
