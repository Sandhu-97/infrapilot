require "spec_helper"

describe "profile::python" do
  let(:params) { { "version" => "3.11", "pip_packages" => ["requests", "flask"] } }

  it { is_expected.to compile.with_all_deps }
  it "installs the requested interpreter version" do
    is_expected.to contain_package("python3.11").with_ensure("installed")
  end
  it "installs pip" do
    is_expected.to contain_package("python3-pip").with_ensure("installed")
  end
  it "installs the requested pip packages through pip3" do
    is_expected.to contain_package("requests").with_ensure("installed").with_provider("pip3")
    is_expected.to contain_package("flask").with_ensure("installed").with_provider("pip3")
  end
  it "requires pip before installing packages" do
    is_expected.to contain_package("requests").that_requires("Package[python3-pip]")
  end
  it "declares no service, because python has none" do
    expect(subject).not_to contain_service("python")
  end
end
