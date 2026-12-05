config {
  format           = "compact"
  call_module_type = "local"
}

# The recommended preset is a floor, not a ceiling: these three catch the mistakes that survive a
# review because they look tidy - an undocumented variable, an output nobody reads, a provider that
# is required and never used.
plugin "terraform" {
  enabled = true
  preset  = "recommended"
  source  = "github.com/terraform-linters/tflint-ruleset-terraform"
  version = "0.17.0"
}

rule "terraform_documented_variables" {
  enabled = true
}

rule "terraform_documented_outputs" {
  enabled = true
}

rule "terraform_unused_required_providers" {
  enabled = true
}
