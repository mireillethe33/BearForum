    eligible = [
        (i + 1, name, color)
        for i, (name, color) in enumerate(RANKS)
        if i + 1 < g.user['rank_level']
    ]

    return render_template(
        'manage_rank.html',
        target=target,
        history=history,
        eligible=eligible
    )


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
