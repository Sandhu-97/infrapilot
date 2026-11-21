class profile::python (
  String $version = '3.12',
  Array[String] $pip_packages = [],
) {
  package { "python${version}":
    ensure => installed,
  }

  package { 'python3-pip':
    ensure => installed,
  }

  if $pip_packages != [] {
    package { $pip_packages:
      ensure   => installed,
      provider => 'pip3',
      require  => Package['python3-pip'],
    }
  }
}
