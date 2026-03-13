import adapters


def main() -> None:
    print("Adapters are ready:")
    for name in adapters.__all__:
        print(f"- {name}")


if __name__ == "__main__":
    main()
