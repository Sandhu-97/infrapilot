require "spec_helper"

describe "profile::docker" do
  let(:params) { { "channel" => "test", "default_user" => "ubuntu" } }

  it { is_expected.to compile.with_all_deps }
  it { is_expected.to contain_package("docker.io").with_ensure("latest") }
  it { is_expected.to contain_service("docker").with_ensure("running").with_enable(true) }
  it { is_expected.to contain_group("docker") }
  it "adds the default user to the docker group" do
    is_expected.to contain_exec("add ubuntu to the docker group")
      .with_command(%r{usermod -aG docker ubuntu})
  end
end
