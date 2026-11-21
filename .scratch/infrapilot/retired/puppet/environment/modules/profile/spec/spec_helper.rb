require "rspec-puppet"

RSpec.configure do |config|
  config.module_path = File.expand_path("/workspace/puppet/environment/modules")
  config.manifest = File.expand_path("../../manifests/site.pp", __dir__)
  config.default_facts = {
    "os" => { "family" => "Debian", "name" => "Ubuntu", "release" => { "major" => "24.04" } },
    "networking" => { "fqdn" => "node.infrapilot.local", "hostname" => "node" },
  }
end
