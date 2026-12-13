output "public_ip" {
  description = "VM SSH address; the app ports are not publicly reachable."
  value       = azurerm_public_ip.app.ip_address
}

output "ssh_command" {
  value = "ssh menuadmin@${azurerm_public_ip.app.ip_address}"
}

output "tunnel_command" {
  description = "Use local port 3002 to avoid colliding with the local frontend on 3001."
  value       = "ssh -N -L 3002:127.0.0.1:3001 menuadmin@${azurerm_public_ip.app.ip_address}"
}
