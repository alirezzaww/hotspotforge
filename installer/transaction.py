class RollbackError(RuntimeError):
    pass


class InstallationTransaction:

    def __init__(self):
        self._operations = []
        self.state = "open"

    def execute(self, name, apply, undo):
        if self.state != "open":
            raise RuntimeError("Transaction is not open")

        self._operations.append((name, undo))

        try:
            result = apply()
            print("PASS:", name)
            return result

        except BaseException as original:
            try:
                self.rollback()

            except RollbackError as error:
                raise error from original

            raise

    def rollback(self):
        if self.state != "open":
            raise RuntimeError("Transaction is not open")

        self.state = "rolling-back"
        failures = []

        while self._operations:
            name, undo = self._operations.pop()

            try:
                undo()
                print("ROLLBACK:", name)

            except BaseException:
                failures.append(name)

        if failures:
            self.state = "rollback-failed"

            raise RollbackError(
                "Rollback incomplete: "
                + ", ".join(failures)
            )

        self.state = "rolled-back"

    def commit(self):
        if self.state != "open":
            raise RuntimeError("Transaction is not open")

        self._operations.clear()
        self.state = "committed"

        print("PASS: Installation transaction committed")
