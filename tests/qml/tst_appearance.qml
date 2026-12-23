import QtQuick
import QtTest
import "../../shell/components/Appearance.js" as Appearance

TestCase {
    name: "Appearance"
    function test_saveOutcome() {
        const complete = Appearance.saveResult(0, 0, '{}', "", false);
        verify(complete.published && !complete.needsSync);
        compare(complete.error, "");
        const partial = Appearance.saveResult(1, 0, '{"saved":true}', "重载失败\n", false);
        verify(partial.published && partial.needsSync);
        compare(partial.error, "重载失败");
        const failed = Appearance.saveResult(1, 0, "invalid", "写入失败", false);
        verify(!failed.published && !failed.needsSync);
        compare(failed.error, "写入失败");
        const retry = Appearance.saveResult(1, 1, "", "", true);
        verify(retry.published && retry.needsSync);
        verify(retry.error.length > 0);
        verify(!Appearance.saveResult(0, 0, '{}', "", true).needsSync);
    }
    function test_latestSelection() {
        const choices = [];
        for (let index = 0; index < 20; ++index)
            choices.push(Appearance.selection(["preview", index], ["apply", index]));
        const latest = choices[19];
        compare(Appearance.confirm(latest), null);
        compare(Appearance.confirm(latest), null);
        for (let i = 18; i >= 0; --i)
            verify(Appearance.finish(latest, choices[i], true).stale);
        compare(Appearance.finish(latest, latest, true).save, ["apply", 19]);
        compare(Appearance.finish(latest, latest, true).save, null);
    }
    function test_cancelOrChangeScreen() {
        const screenA = Appearance.selection(["preview", "A"], ["set", "A"]);
        const screenB = Appearance.selection(["preview", "B"], ["set", "B"]);
        Appearance.confirm(screenA);
        verify(Appearance.finish(null, screenA, true).stale);
        verify(Appearance.finish(screenB, screenA, true).stale);
        compare(Appearance.finish(screenB, screenB, true).save, null);
        compare(Appearance.confirm(screenB), ["set", "B"]);
        const reopened = Appearance.selection(["preview", "B"], ["set", "B"]);
        verify(Appearance.finish(reopened, screenB, true).stale);
        const data = { screen: "A", items: [], directory: "/tmp" };
        verify(Appearance.validCatalog(data, "A"));
        verify(!Appearance.validCatalog(data, "B"));
        verify(!Appearance.validCatalog(null, "A"));
    }
    function test_failedPreview() {
        const choice = Appearance.selection(["preview"], ["apply"]);
        Appearance.confirm(choice);
        compare(Appearance.finish(choice, choice, false).save, null);
        verify(!choice.ready && !choice.queued);
    }
}
