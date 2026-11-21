require "spec_helper"

describe "profile::nginx" do
  let(:params) { { "listen_port" => 8080, "server_name" => "infrapilot.test" } }

  it { is_expected.to compile.with_all_deps }
  it { is_expected.to contain_package("nginx").with_ensure("installed") }
  it { is_expected.to contain_service("nginx").with_ensure("running").with_enable(true) }
  it "serves on the requested port" do
    is_expected.to contain_file("/etc/nginx/conf.d/infrapilot.conf")
      .with_content(%r{listen\s+8080;})
  end
  it "uses the requested server name" do
    is_expected.to contain_file("/etc/nginx/conf.d/infrapilot.conf")
      .with_content(%r{server_name\s+infrapilot\.test;})
  end
end
