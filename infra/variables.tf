variable "subscription_id" {
  description = "Azure subscription ID (not a credential)."
  type        = string
}

variable "name" {
  description = "Short resource prefix."
  type        = string
  default     = "menu-demo"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.name))
    error_message = "Use 3 to 20 lowercase letters, digits or hyphens, starting with a letter."
  }
}

variable "location" {
  type        = string
  description = "Azure region; verify VM availability in your subscription."
  default     = "westeurope"
}

variable "vm_size" {
  type        = string
  description = "VM size for building and running both containers."
  default     = "Standard_B2s"
}

variable "ssh_public_key" {
  type        = string
  description = "Your existing OpenSSH public key. Never provide a private key."
  validation {
    condition     = can(regex("^ssh-(ed25519|rsa) [A-Za-z0-9+/=]+", trimspace(var.ssh_public_key)))
    error_message = "Provide an OpenSSH ed25519 or RSA public key."
  }
}

variable "admin_cidr" {
  type        = string
  description = "Your public IPv4 address with /32; only this address may connect using SSH."
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && endswith(var.admin_cidr, "/32")
    error_message = "Use a single trusted IPv4 address with /32; broad public SSH access is disabled."
  }
}
