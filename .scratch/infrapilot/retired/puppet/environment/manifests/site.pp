# Contract with the Terraform bootstrap: the instance writes
# /etc/puppetlabs/facter/facts.d/infrapilot.json as
# {"infrapilot": {"profiles": {"<name>": {"<param>": <value>}}}}, where <name>
# is one of nginx, python, java or docker and the params match that class.
$profiles = $facts.dig('infrapilot', 'profiles')

if $profiles =~ Hash and !empty($profiles) {
  $profiles.each |String $name, Hash $params| {
    class { "profile::${name}": * => $params }
  }
}
