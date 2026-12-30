{
  description = "Machine-local NixOS workstation for eiwosq/nixos";

  inputs = {
    # The private checkout lives inside /etc/nixos/workstation. This keeps the
    # input available in pure evaluation mode without storing a GitHub token.
    workstation.url = "path:./workstation";
    nixpkgs.follows = "workstation/nixpkgs";
    home-manager.follows = "workstation/home-manager";
  };

  outputs = { nixpkgs, home-manager, workstation, ... }: {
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
