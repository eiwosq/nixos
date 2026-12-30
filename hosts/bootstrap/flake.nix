{
  description = "Machine-local NixOS host for eiwosq/nixos";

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
    # Keep the temporary Bootstrap output as a rollback/fallback generation.
    nixosConfigurations.bootstrap = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./hardware-configuration.nix
        workstation.nixosModules.bootstrap
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.ilumjin = workstation.homeManagerModules.bootstrap;
        }
      ];
    };

    # Workstation is composed directly from its system profile and host boot
    # policy. It must not inherit the Bootstrap module.
    nixosConfigurations.workstation = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./hardware-configuration.nix
        ./workstation/hosts/workstation/boot.nix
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
