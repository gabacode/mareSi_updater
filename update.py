import argparse
import logging
import os
import sys

import logs
from config import MARESI_FAILED_FLAG
from countries import UpdateCancelled, it


def main():
    parser = argparse.ArgumentParser(description="Update areas")
    parser.add_argument("--minify", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logs.setup(args.verbose)

    if os.path.exists(MARESI_FAILED_FLAG):
        os.remove(MARESI_FAILED_FLAG)
    it.run(minify=args.minify, limit=args.limit)


if __name__ == "__main__":
    try:
        main()
    except UpdateCancelled as error:
        logging.error(error)
        sys.exit(1)
    except Exception as error:
        logging.exception(f"An error occurred: {error}")
        sys.exit(1)
    logging.info("Done")
