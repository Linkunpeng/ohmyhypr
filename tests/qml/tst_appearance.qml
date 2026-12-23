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
}
