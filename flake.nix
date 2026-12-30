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
    # Shared host identity is composed by both physical profiles and the
    # evaluation-only targets; hardware-specific files remain host-local.
    nixosModules.host = import ./modules/host.nix;
    # Physical-machine GRUB/UEFI policy; compose in the machine-local Flake,
    # never implicitly through a reusable Bootstrap or Workstation profile.
    nixosModules.boot = import ./modules/boot.nix;

    # Reusable, hardware-independent profile modules.
    nixosModules.bootstrap = import ./modules/bootstrap.nix;
    homeManagerModules.bootstrap = import ./home/bootstrap.nix;
    nixosModules.workstation = {
      imports = [
        (import ./modules/workstation.nix)
        ({ ... }: {
          nixpkgs.overlays = [ nix-vscode-extensions.overlays.default ];
        })
      ];
    };
    homeManagerModules.workstation = import ./home/workstation.nix;

    # Evaluation-only Bootstrap target. The synthetic hardware fixture has no
    # real disk identifiers and exists only to validate module evaluation.
    # Never boot or activate nixosConfigurations.bootstrap-check.
    nixosConfigurations.bootstrap-check = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./modules/host.nix
        ./modules/bootstrap.nix
        ./hosts/bootstrap/check-hardware.nix
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.ilumjin = import ./home/bootstrap.nix;
        }
      ];
    };

    # Evaluation-only Workstation target. It uses the same profile modules
    # and Home Manager configuration as the physical workstation; only its
    # hardware fixture differs. Never boot or activate this output.
    nixosConfigurations.audit = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./hosts/audit/configuration.nix
        ./hosts/audit/placeholder-hardware.nix
        ({ ... }: {
          nixpkgs.overlays = [ nix-vscode-extensions.overlays.default ];
        })
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.ilumjin = import ./home/workstation.nix;
        }
      ];
    };
  };
}
