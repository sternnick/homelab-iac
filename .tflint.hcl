config {
  format           = "compact"
  call_module_type = "local"
}

# No `plugin` block on purpose. TFLint 0.66 bundles the terraform ruleset, and declaring the plugin
# anyway makes `tflint --init` fetch a release from the GitHub API - which on a shared CI runner
# answered 403 "rate limit exceeded" on 2026-12-05 and failed a job whose code was clean. A gate that
# depends on an unauthenticated third-party API is a gate that fails for reasons unrelated to the
# change, and the usual reaction to that is to switch it off.
#
# The rules below are the ones worth having beyond the recommended preset: an undocumented variable,
# an output nobody reads, a provider that is required and never used.
rule "terraform_documented_variables" {
  enabled = true
}

rule "terraform_documented_outputs" {
  enabled = true
}

rule "terraform_unused_required_providers" {
  enabled = true
}
