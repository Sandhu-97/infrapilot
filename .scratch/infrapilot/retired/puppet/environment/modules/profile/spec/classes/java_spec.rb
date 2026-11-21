require "spec_helper"

describe "profile::java" do
  let(:params) { { "version" => "17" } }

  it { is_expected.to compile.with_all_deps }
  it "installs the requested JDK" do
    is_expected.to contain_package("openjdk-17-jdk").with_ensure("installed")
  end
  it "declares no service, because a JDK has none" do
    expect(subject).not_to contain_service("java")
  end
end
