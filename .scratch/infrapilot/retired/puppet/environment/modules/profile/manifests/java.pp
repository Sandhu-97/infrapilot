class profile::java (
  String $version = '21',
) {
  package { "openjdk-${version}-jdk":
    ensure => installed,
  }
}
