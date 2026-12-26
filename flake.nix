{
  description = "Personal NixOS workstation";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
    home-manager = {
      url = "github:nix-community/home-manager/release-26.11";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-vscode-extensions = {
      url = "github:nix-community/nix-vscode-extensions/14fb3b69a2d05dc4bfe8ba2ef394e9d5170ae62a";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = { nixpkgs, home-manager, nix-vscode-extensions, ... }: {
    nixosConfigurations.vm = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./hosts/vm/configuration.nix
        ./hosts/vm/hardware-configuration.nix
        ./hosts/vm/boot.nix
        ({ ... }: {
          nixpkgs.overlays = [ nix-vscode-extensions.overlays.default ];
        })
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.ilumjin = import ./home/home.nix;
        }
      ];
    };
    nixosConfigurations.audit = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./hosts/vm/configuration.nix
        ({ ... }: {
          boot.loader.grub.enable = false;
          fileSystems."/" = { device = "/dev/audit-placeholder"; fsType = "ext4"; };
        })
        ({ ... }: {
          nixpkgs.overlays = [ nix-vscode-extensions.overlays.default ];
        })
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.ilumjin = import ./home/home.nix;
        }
      ];
    };
  };
}
