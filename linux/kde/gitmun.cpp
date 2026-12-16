#include <KAbstractFileItemActionPlugin>
#include <KFileItemListProperties>
#include <KPluginFactory>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QHash>
#include <QLibrary>
#include <QMenu>
#include <QProcess>

class GitmunMenu : public KAbstractFileItemActionPlugin
{
    Q_OBJECT
public:
    explicit GitmunMenu(QObject *parent, const QVariantList &)
        : KAbstractFileItemActionPlugin(parent) {}

    QList<QAction *> actions(const KFileItemListProperties &items, QWidget *parent) override
    {
#ifdef GITMUN_SHELL_LAUNCHER
        const auto launcher = QStringLiteral(GITMUN_SHELL_LAUNCHER);
#else
        const auto launcher = QDir::homePath() + "/.local/bin/gitmun-shell-core";
#endif
        if (!QFileInfo(launcher).isExecutable() || items.urlList().isEmpty())
            return {};

        QStringList paths;
        QList<QByteArray> encoded;
        QList<const char *> names;
        for (const auto &url : items.urlList()) {
            if (!url.isLocalFile() || !url.host().isEmpty())
                return {};
            paths << url.toLocalFile();
            encoded << QFile::encodeName(paths.last());
            names << encoded.last().constData();
        }
        using Visitor = void (*)(void *, const char *, const char *, bool);
        using Query = void (*)(const char *const *, size_t, Visitor, void *);
#ifdef GITMUN_SHELL_LIBRARY
        static QLibrary library(QStringLiteral(GITMUN_SHELL_LIBRARY));
#else
        static QLibrary library(QDir::homePath() + "/.local/lib/gitmun-shell/libgitmun_shell_core.so");
#endif
        auto query = reinterpret_cast<Query>(library.resolve("gitmun_menu_actions"));
        if (!query)
            return {};

        struct Action {
            QString id;
            QString label;
            bool separator;
        };
        QList<Action> actions;
        query(names.constData(), names.size(), [](void *context, const char *id, const char *label, bool separator) {
            static_cast<QList<Action> *>(context)->append({QString::fromUtf8(id), tr(label), separator});
        }, &actions);
        if (actions.isEmpty())
            return {};

        auto *menu = new QMenu(QStringLiteral("Gitmun"), parent);
        menu->setIcon(QIcon::fromTheme("gitmun-shell"));
        static const QHash<QString, QStringList> icons = {
            {"open", {"folder-open"}},
            {"open-new", {"window-new"}},
            {"update", {"go-down"}},
            {"commit", {"vcs-commit", "object-select-symbolic"}},
            {"push", {"vcs-push", "go-up"}},
            {"add", {"list-add"}},
            {"log", {"view-history", "document-open-recent"}},
            {"clone-here", {"edit-copy"}},
            {"init-here", {"folder-new"}},
        };
        for (const auto &action : actions) {
            QIcon icon;
            for (const auto &name : icons.value(action.id)) {
                icon = QIcon::fromTheme(name);
                if (!icon.isNull())
                    break;
            }
            menu->addAction(icon, action.label, [launcher, id = action.id, paths] {
                QProcess::startDetached(launcher, QStringList{id} + paths);
            });
            if (action.separator)
                menu->addSeparator();
        }
        return {menu->menuAction()};
    }
};

K_PLUGIN_CLASS_WITH_JSON(GitmunMenu, "gitmun.json")
#include "gitmun.moc"
