from kit import *


class Explainer(ExplainerScene):
    def construct(self):
        with self.voice("So, why do some requests fail while others sail through? Let's find out."):
            self.title_card("How <system> handles <situation>", "and what each part does", hold=0)
        self.problem()
        self.chapter_one()
        self.summary()

    def problem(self):
        rule = Text("Every request gets one budget: 1M rows", font_size=28).to_edge(UP, buff=0.4)
        m, value, _ = meter(max_value=2_500_000, limit=1_000_000)
        m.move_to(DOWN * 1.5)
        with self.voice("Every request gets the same budget. Think of it as a million rows it's allowed to read."):
            self.play(Write(rule))
            self.play(FadeIn(m))
        with self.voice("And here's the problem. A big request blows right past it."):
            self.play(value.animate.set_value(1_600_000), run_time=2)
            self.caption("A big request reads more than the budget allows", wait=0, color=BAD)
        self.clear_all()

    def chapter_one(self):
        m, value, _ = meter(max_value=2_500_000, limit=1_000_000)
        m.move_to(DOWN * 1.5)
        value.set_value(1_600_000)
        with self.voice("So what's the fix? Start with the same request, still over budget."):
            self.chapter(1, "The fix")
            self.add(m)
            self.caption("Before: over the budget", wait=0, color=BAD)
        with self.voice("Now it reads only the rows it needs, and look, it drops to about a quarter."):
            self.play(value.animate.set_value(400_000), run_time=2)
            self.caption("After: the same request reads a quarter of the rows", wait=0, color=OK)
        self.say(
            "The catch? If the data itself is bigger than the budget, this won't save you.",
            "Limit: it does not help when the data itself is larger than the budget",
        )
        self.clear_all()

    def summary(self):
        with self.voice("So, to sum it up. Here's what each fix helps with."):
            self.summary_table("What each fix helps", [("1. The fix", "short ranges")], hold=0)
        self.wait(1.5)
