class profile::docker (
  Enum['stable', 'test'] $channel = 'stable',
  String $default_user = 'ubuntu',
) {
  $package_ensure = $channel ? {
    'test'  => 'latest',
    default => 'installed',
  }

  package { 'docker.io':
    ensure => $package_ensure,
  }

  service { 'docker':
    ensure  => running,
    enable  => true,
    require => Package['docker.io'],
  }

  group { 'docker':
    ensure => present,
  }

  exec { "add ${default_user} to the docker group":
    command => "/usr/sbin/usermod -aG docker ${default_user}",
    unless  => "/usr/bin/id -nG ${default_user} | /usr/bin/grep -qw docker",
    require => [Package['docker.io'], Group['docker']],
  }
}
