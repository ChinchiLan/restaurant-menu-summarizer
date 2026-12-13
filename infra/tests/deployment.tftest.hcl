mock_provider "azurerm" {}

variables {
  subscription_id = "00000000-0000-0000-0000-000000000000"
  admin_cidr      = "203.0.113.10/32"
  ssh_public_key  = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC test"
}

run "private_demo" {
  command = plan
  assert {
    condition     = azurerm_linux_virtual_machine.app.disable_password_authentication
    error_message = "SSH must require a key."
  }
  assert {
    condition = length(azurerm_network_security_group.app.security_rule) == 2 && alltrue([
      for rule in azurerm_network_security_group.app.security_rule :
      rule.access != "Allow" || (rule.destination_port_range == "22" && rule.source_address_prefix == var.admin_cidr)
    ])
    error_message = "Only the trusted administrator may reach SSH; no public app ports."
  }
}

run "reject_public_ssh" {
  command = plan
  variables {
    admin_cidr = "0.0.0.0/0"
  }
  expect_failures = [var.admin_cidr]
}
