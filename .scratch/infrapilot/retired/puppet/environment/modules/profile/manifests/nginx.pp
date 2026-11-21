class profile::nginx (
  Integer[1, 65535] $listen_port = 80,
  String $server_name = $facts['networking']['fqdn'],
) {
  package { 'nginx':
    ensure => installed,
  }

  file { '/etc/nginx/conf.d/infrapilot.conf':
    ensure  => file,
    content => template('profile/nginx.conf.erb'),
    require => Package['nginx'],
    notify  => Service['nginx'],
  }

  service { 'nginx':
    ensure  => running,
    enable  => true,
    require => Package['nginx'],
  }
}
