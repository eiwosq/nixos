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
    stylix = {
      url = "github:nix-community/stylix/release-26.11";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = { nixpkgs, home-manager, nix-vscode-extensions, stylix, ... }: {
    # Reusable, hardware-independent Bootstrap building blocks. The physical
    # host wrapper under hosts/bootstrap/flake.nix combines these with the
    # hardware-configuration.nix generated on the target machine.
    nixosModules.bootstrap = import ./modules/bootstrap.nix;
    homeManagerModules.bootstrap = import ./home/bootstrap.nix;
    nixosModules.workstation = {
      imports = [
        stylix.nixosModules.stylix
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

    # Evaluation-only target. Its system and Home Manager profiles are shared
    # with the future physical workstation; only the placeholder hardware
    # module differs. This output must never be booted or activated.
    nixosConfigurations.audit = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        stylix.nixosModules.stylix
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
