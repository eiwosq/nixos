{
  description = "Machine-local host profiles for eiwosq/nixos";

  inputs = {
    # The private Git checkout lives at /etc/nixos/workstation, inside this
    # machine-local Flake root. The user's ~/Data/Projects/nixos path is a
    # relative symlink to the same checkout. Keeping the input inside the
    # Flake tree works in pure evaluation mode and avoids stored GitHub tokens.
    workstation.url = "path:./workstation";
    nixpkgs.follows = "workstation/nixpkgs";
    home-manager.follows = "workstation/home-manager";
  };

  outputs = { nixpkgs, home-manager, workstation, ... }: {
    # Both profiles use the same physical host settings and generated hardware.
    nixosConfigurations.bootstrap = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./hardware-configuration.nix
        workstation.nixosModules.host
        workstation.nixosModules.boot
        workstation.nixosModules.bootstrap
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.ilumjin = workstation.homeManagerModules.bootstrap;
        }
      ];
    };

    # Workstation is independent: it composes its own system profile and
    # Home Manager profile without importing the Bootstrap profile.
    nixosConfigurations.workstation = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./hardware-configuration.nix
        workstation.nixosModules.host
        workstation.nixosModules.boot
        workstation.nixosModules.workstation
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.ilumjin = workstation.homeManagerModules.workstation;
        }
      ];
    };
  };
}
