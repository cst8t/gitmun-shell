#include <KAbstractFileItemActionPlugin>
#include <KFileItem>
#include <KFileItemListProperties>
#include <KPluginFactory>
#include <KPluginMetaData>
#include <QApplication>
#include <QMenu>
#include <QDebug>

int main(int argc, char **argv)
{
    QApplication app(argc, argv);
    QWidget parent;
    auto metadata = KPluginMetaData::findPluginById("kf6/kfileitemaction", "gitmunmenu");
    auto result = KPluginFactory::instantiatePlugin<KAbstractFileItemActionPlugin>(metadata, &parent);
    if (!result) {
        qWarning() << result.errorString;
        return 1;
    }
    KFileItemList items;
    for (const auto &path : app.arguments().mid(2))
        items.append(KFileItem(QUrl::fromLocalFile(path)));
    const auto actions = result.plugin->actions(KFileItemListProperties(items), &parent);
    if (actions.isEmpty())
        return app.arguments().at(1) == "0" ? 0 : 1;
    auto *menu = actions.first()->menu();
    QStringList labels;
    for (auto *action : menu->actions())
        if (!action->isSeparator())
            labels << action->text();
    qInfo() << labels;
    menu->ensurePolished();
    menu->resize(menu->sizeHint());
    menu->grab().save(qEnvironmentVariable("HOME") + "/menu-" + app.arguments().at(1) + ".png");
    return labels.size() == app.arguments().at(1).toInt() ? 0 : 1;
}
